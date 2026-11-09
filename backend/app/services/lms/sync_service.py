import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models.activity import ActivityLog
from app.models.assignment import Assignment, AssignmentFile
from app.models.course import Course
from app.models.lms import LMSConnection
from app.models.notification import Notification
from app.services.auth_service import decrypt_secret
from app.services.lms.moodle import MoodleClient, MoodleAPIError


class LMSSyncService:
    """Orchestrates bidirectional synchronization between LMS accounts and UniMate AI."""

    @staticmethod
    async def sync_connection(
        db: AsyncSession,
        connection_id: str,
        custom_client: Optional[MoodleClient] = None,
    ) -> Dict[str, Any]:
        """Synchronize courses, assignments, and attachments for a given LMS connection."""
        stmt = (
            select(LMSConnection)
            .where(LMSConnection.id == connection_id)
            .options(selectinload(LMSConnection.courses).selectinload(Course.assignments))
        )
        res = await db.execute(stmt)
        lms_conn = res.scalar_one_or_none()

        if not lms_conn:
            raise ValueError(f"LMS connection '{connection_id}' not found.")
        if not lms_conn.is_active:
            raise ValueError(f"LMS connection '{connection_id}' is inactive.")

        # Initialize client
        if custom_client:
            client = custom_client
        else:
            raw_token = decrypt_secret(lms_conn.encrypted_token)
            if "mock" in raw_token.lower() or "demo" in raw_token.lower() or "university.edu" in lms_conn.base_url:
                from app.services.lms.mock_client import MockLMSClient
                client = MockLMSClient(base_url=lms_conn.base_url, token=raw_token)
            else:
                client = MoodleClient(base_url=lms_conn.base_url, token=raw_token)

        # 1. Validate connection and obtain user info
        user_info = await client.validate_connection()

        # 2. Fetch enrolled courses from LMS
        lms_courses = await client.get_enrolled_courses()

        # Directly query existing courses for this connection to prevent cache desync
        existing_courses_stmt = select(Course).where(Course.lms_connection_id == lms_conn.id)
        existing_courses_res = await db.execute(existing_courses_stmt)
        existing_courses = existing_courses_res.scalars().all()

        existing_courses_map: Dict[str, Course] = {
            str(c.external_course_id): c for c in existing_courses
        }

        courses_created = 0
        courses_updated = 0
        monitored_course_external_ids: List[str] = []
        course_db_map: Dict[str, Course] = {}  # external_course_id -> Course

        for lc in lms_courses:
            if lc.id in existing_courses_map:
                c_db = existing_courses_map[lc.id]
                c_db.course_name = lc.fullname
                c_db.course_code = lc.shortname
                courses_updated += 1
            else:
                c_db = Course(
                    lms_connection_id=lms_conn.id,
                    external_course_id=lc.id,
                    course_name=lc.fullname,
                    course_code=lc.shortname,
                    is_monitored=True,  # Monitor new courses by default
                )
                db.add(c_db)
                courses_created += 1

            course_db_map[lc.id] = c_db
            if c_db.is_monitored:
                monitored_course_external_ids.append(lc.id)

        # Flush to persist courses and obtain database IDs
        await db.flush()

        # 3. Fetch assignments for monitored courses
        assignments_detected = 0
        assignments_updated = 0
        files_downloaded = 0

        if monitored_course_external_ids:
            lms_assignments = await client.get_assignments(monitored_course_external_ids)

            # Query all existing assignments for these courses to prevent duplicates
            monitored_db_course_ids = [course_db_map[eid].id for eid in monitored_course_external_ids]
            assign_stmt = (
                select(Assignment)
                .where(Assignment.course_id.in_(monitored_db_course_ids))
                .options(selectinload(Assignment.files))
            )
            assign_res = await db.execute(assign_stmt)
            existing_assignments = assign_res.scalars().all()
            
            # Map by (course_id, external_assignment_id)
            existing_assign_map: Dict[tuple, Assignment] = {
                (a.course_id, a.external_assignment_id): a for a in existing_assignments
            }

            for la in lms_assignments:
                course_record = course_db_map.get(la.course_id)
                if not course_record:
                    continue

                assign_key = (course_record.id, la.id)

                if assign_key not in existing_assign_map:
                    # NEW ASSIGNMENT DETECTED!
                    new_assign = Assignment(
                        course_id=course_record.id,
                        external_assignment_id=la.id,
                        title=la.name,
                        description_html=la.intro,
                        description_text=la.introtext,
                        deadline=la.duedate,
                        status="DETECTED",
                        task_specification={
                            "moodle_configs": la.configs,
                            "cutoffdate": la.cutoffdate.isoformat() if la.cutoffdate else None,
                            "attachments_count": len(la.attachments),
                        },
                    )
                    db.add(new_assign)
                    await db.flush()
                    assignments_detected += 1

                    # Download permitted attachments
                    assign_dir = os.path.join(settings.UPLOAD_DIR, str(new_assign.id))
                    has_files = False

                    for att in la.attachments:
                        dest_filename = os.path.basename(att.filename)
                        dest_path = os.path.join(assign_dir, dest_filename)
                        try:
                            checksum = await client.download_file(att.fileurl, dest_path)
                            file_size = os.path.getsize(dest_path) if os.path.exists(dest_path) else att.filesize
                            
                            db_file = AssignmentFile(
                                assignment_id=new_assign.id,
                                filename=dest_filename,
                                file_path=dest_path,
                                file_size_bytes=file_size,
                                mime_type=att.mimetype,
                                sha256_checksum=checksum,
                            )
                            db.add(db_file)
                            files_downloaded += 1
                            has_files = True
                        except Exception as e:
                            # Log warning but do not crash sync workflow
                            pass

                    if has_files:
                        new_assign.status = "DOWNLOADED"

                    # Emit student notification only for active/future assignments
                    is_past = bool(la.duedate and la.duedate < datetime.now(timezone.utc))
                    if not is_past:
                        notif = Notification(
                            user_id=lms_conn.user_id,
                            title=f"New Assignment Detected: {la.name}",
                            message=f"Course: {course_record.course_name}. Due: {la.duedate.strftime('%Y-%m-%d %H:%M') if la.duedate else 'No deadline specified'}.",
                            type="info",
                            action_link=f"/assignments/{new_assign.id}",
                        )
                        db.add(notif)

                    # Emit activity log
                    log = ActivityLog(
                        user_id=lms_conn.user_id,
                        entity_type="assignment",
                        entity_id=new_assign.id,
                        action="assignment_detected",
                        details={"title": la.name, "course": course_record.course_name, "external_id": la.id},
                    )
                    db.add(log)

                else:
                    # EXISTING ASSIGNMENT: Check for updates
                    existing_assign = existing_assign_map[assign_key]
                    has_changes = False

                    if existing_assign.title != la.name:
                        existing_assign.title = la.name
                        has_changes = True
                    if la.duedate and existing_assign.deadline != la.duedate:
                        existing_assign.deadline = la.duedate
                        has_changes = True
                    if la.introtext and existing_assign.description_text != la.introtext:
                        existing_assign.description_text = la.introtext
                        existing_assign.description_html = la.intro
                        has_changes = True

                    # Download any new attachments not previously downloaded
                    existing_filenames = {f.filename for f in existing_assign.files}
                    assign_dir = os.path.join(settings.UPLOAD_DIR, str(existing_assign.id))

                    for att in la.attachments:
                        dest_filename = os.path.basename(att.filename)
                        if dest_filename not in existing_filenames:
                            dest_path = os.path.join(assign_dir, dest_filename)
                            try:
                                checksum = await client.download_file(att.fileurl, dest_path)
                                file_size = os.path.getsize(dest_path) if os.path.exists(dest_path) else att.filesize
                                
                                db_file = AssignmentFile(
                                    assignment_id=existing_assign.id,
                                    filename=dest_filename,
                                    file_path=dest_path,
                                    file_size_bytes=file_size,
                                    mime_type=att.mimetype,
                                    sha256_checksum=checksum,
                                )
                                db.add(db_file)
                                files_downloaded += 1
                                has_changes = True
                            except Exception:
                                pass

                    if has_changes:
                        assignments_updated += 1
                        # If existing generated work was already approved or in review, warn student
                        if existing_assign.status in ["READY_FOR_APPROVAL", "APPROVED", "REVIEWING"]:
                            existing_assign.status = "NEEDS_STUDENT_INPUT"
                            existing_assign.needs_clarification_prompt = "Instructor updated instructions or files on Moodle after draft was prepared."
                            
                            warn_notif = Notification(
                                user_id=lms_conn.user_id,
                                title=f"Assignment Updated on Moodle: {la.name}",
                                message="Instructor updated assignment specifications or attachments. Please re-review.",
                                type="warning",
                                action_link=f"/assignments/{existing_assign.id}",
                            )
                            db.add(warn_notif)

        # 4. Update sync metadata
        lms_conn.last_synced_at = datetime.now(timezone.utc)
        await db.commit()

        return {
            "success": True,
            "site_name": user_info.sitename,
            "student_name": user_info.fullname,
            "courses_created": courses_created,
            "courses_updated": courses_updated,
            "assignments_detected": assignments_detected,
            "assignments_updated": assignments_updated,
            "files_downloaded": files_downloaded,
            "last_synced_at": lms_conn.last_synced_at.isoformat(),
        }
