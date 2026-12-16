# Agriculture FPO System — Rollback Procedure

## 1. Purpose
This document explains how to roll back the Agriculture FPO application to a previous Kubernetes Deployment revision if a new deployment causes problems.

## 2. Check Deployment Status

```bash
kubectl get deployments
kubectl get pods
kubectl rollout history deployment/agriculture-fpo
```

## 3. Roll Back to Previous Revision

```bash
kubectl rollout undo deployment/agriculture-fpo
kubectl rollout status deployment/agriculture-fpo
kubectl get pods
```

## 4. Roll Back to a Specific Revision

```bash
kubectl rollout history deployment/agriculture-fpo
kubectl rollout undo deployment/agriculture-fpo --to-revision=REVISION_NUMBER
```

Replace `REVISION_NUMBER` with the required revision number.

## 5. Verify Application Health

Find the running Pod:

```bash
kubectl get pods
```

Start port forwarding using the actual Pod name:

```bash
kubectl port-forward pod/POD_NAME 8082:8000
```

Open:

http://127.0.0.1:8082/health

## 6. Database Safety

- Farmer records are stored in a Persistent Volume Claim (PVC).
- Rolling back the Deployment does not automatically roll back database contents.
- Do not delete the PVC during application rollback.
- Create and verify a database backup before database recovery.

## 7. Rollback Verification Results

- Pod status: 1/1 Running.
- Health endpoint: healthy.
- Farmer records after rollback: 2.
- PVC data persistence: verified.

## 8. Important Notes

- This procedure was tested in the local Docker Desktop Kubernetes environment.
- Deployment rollback does not guarantee recovery from database corruption.
- The actual previous application image version must be preserved for reliable image rollback.
- Use tested backups for database recovery.
