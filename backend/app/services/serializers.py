"""岗位序列化。"""
from ..models import Job


def job_to_dict(job: Job) -> dict:
    return {
        "id": job.id,
        "source_job_id": job.source_job_id,
        "title": job.title,
        "company": job.company,
        "company_nature": job.company_nature,
        "location": job.location,
        "education": job.education,
        "major_requirement": job.major_requirement,
        "recruit_type": job.recruit_type,
        "graduation_year": job.graduation_year,
        "political_status": job.political_status,
        "age_limit": job.age_limit,
        "language_req": job.language_req,
        "work_experience": job.work_experience,
        "deadline": job.deadline.isoformat() if job.deadline else None,
        "deadline_kind": job.deadline_kind,
        "salary": job.salary,
        "description": job.description,
        "source_url": job.source_url,
        "source_policy_class": job.source_policy_class,
        "publish_date": job.publish_date.isoformat() if job.publish_date else None,
        "collected_at": job.collected_at.isoformat() if job.collected_at else None,
        "is_expired": job.is_expired,
        "is_demo": job.source_policy_class == "demo",
    }


def job_with_match(job: Job, match: dict | None) -> dict:
    data = job_to_dict(job)
    data["match"] = match
    return data
