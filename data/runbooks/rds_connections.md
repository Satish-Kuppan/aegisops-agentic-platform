# AWS RDS Connection Timeout (FATAL: too many connections)

## Symptoms
- FastAPI or backend throws OperationalError: FATAL: too many connections
- Database CPU looks normal but new API requests hang and return 504

## Root Cause
App workers opened too many idle DB connections without pooling, hitting RDS max_connections limit.

## Fix Steps
1. Check active sessions in Postgres: SELECT count(*) FROM pg_stat_activity;
2. Terminate idle connections older than 10 mins if urgent.
3. Reduce SQLAlchemy pool_size to 5 and max_overflow to 10 per worker.
4. Enable RDS Proxy if running more than 10 container replicas.