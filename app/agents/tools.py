from sqlalchemy import text
from app.db.database import engine


def check_service_health(service_name: str) -> dict:
    # check latest status of a service from our postgres status table
    if not service_name:
        return {"found": False, "message": "no service name provided"}

    clean_name = service_name.strip().lower()
    sql = text("""
        SELECT service_name, status, last_error, updated_at
        FROM service_status
        WHERE LOWER(service_name) = :name
        LIMIT 1;
    """)
    with engine.connect() as conn:
        row = conn.execute(sql, {"name": clean_name}).mappings().first()

    if not row:
        return {
            "found": False,
            "service_name": clean_name,
            "message": f"no live telemetry found for {clean_name}",
        }

    return {
        "found": True,
        "service_name": row["service_name"],
        "status": row["status"],
        "last_error": row["last_error"],
    }