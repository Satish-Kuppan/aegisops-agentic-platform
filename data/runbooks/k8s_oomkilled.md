# Kubernetes Pod CrashLoopBackOff (Exit Code 137)

## Symptoms
- Pod status shows CrashLoopBackOff or OOMKilled
- Container exit code is 137
- Service logs stop suddenly without stack trace

## Root Cause
Exit code 137 means Linux kernel killed the container because it used more memory than its Kubernetes memory limit.

## Fix Steps
1. Check pod describe output: kubectl describe pod <pod-name> -n <namespace>
2. Confirm Last State is Terminated and Reason is OOMKilled.
3. Increase memory limit in deployment yaml (for example from 512Mi to 1Gi).
4. Apply changes and watch rollout: kubectl rollout status deployment/<service-name>