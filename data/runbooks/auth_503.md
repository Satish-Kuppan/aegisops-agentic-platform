# Auth Service 503 Upstream Connect Error

## Symptoms
- Users see 503 Service Unavailable on login
- Gateway logs show upstream connect error or disconnect/reset before headers

## Root Cause
Usually happens when Redis session cache is unreachable or TLS cert expired on internal load balancer.

## Fix Steps
1. Check auth-service health endpoint /healthz.
2. Verify Redis connectivity from inside the container.
3. Restart auth-service deployment only after confirming Redis is back online.