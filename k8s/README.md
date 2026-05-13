# Kubernetes Deployment Guide

This directory contains Kubernetes manifests for deploying the Personalized Wealth & Market Intelligence Suite.

## Directory Structure

```
k8s/
├── deployments/       # Deployment manifests for all services
├── services/          # Service definitions (ClusterIP and LoadBalancer)
├── configmaps/        # Non-secret configuration
├── secrets/           # Secret configuration (template only)
├── pvcs/              # PersistentVolumeClaims for stateful services
├── hpa/               # HorizontalPodAutoscaler for auto-scaling
└── README.md          # This file
```

## Prerequisites

1. **Kubernetes Cluster**: v1.24+ recommended
2. **kubectl**: Configured to access your cluster
3. **Storage Class**: Ensure a storage class named `standard` exists (or modify PVCs)
4. **Container Registry**: Push backend and frontend images to your registry
5. **Secrets**: Create actual secrets from the template

## Quick Start

### 1. Create Secrets

```bash
# Copy the template
cp k8s/secrets/app-secrets.yaml.template k8s/secrets/app-secrets.yaml

# Edit and add base64-encoded secrets
# Example: echo -n "your-password" | base64
nano k8s/secrets/app-secrets.yaml

# Apply secrets
kubectl apply -f k8s/secrets/app-secrets.yaml
```

### 2. Apply ConfigMaps

```bash
kubectl apply -f k8s/configmaps/app-config.yaml
```

### 3. Create PersistentVolumeClaims

```bash
kubectl apply -f k8s/pvcs/
```

### 4. Deploy Services

```bash
# Deploy all services
kubectl apply -f k8s/services/services.yaml
```

### 5. Deploy Applications

```bash
# Deploy stateful services first
kubectl apply -f k8s/deployments/postgresql.yaml
kubectl apply -f k8s/deployments/redis.yaml
kubectl apply -f k8s/deployments/chromadb.yaml
kubectl apply -f k8s/deployments/ollama.yaml

# Wait for stateful services to be ready
kubectl wait --for=condition=ready pod -l component=postgresql --timeout=300s
kubectl wait --for=condition=ready pod -l component=redis --timeout=300s

# Deploy application services
kubectl apply -f k8s/deployments/fastapi-backend.yaml
kubectl apply -f k8s/deployments/celery-worker.yaml
kubectl apply -f k8s/deployments/nextjs-frontend.yaml
kubectl apply -f k8s/deployments/nginx.yaml
```

### 6. Apply HorizontalPodAutoscaler

```bash
kubectl apply -f k8s/hpa/celery-worker-hpa.yaml
```

### 7. Verify Deployment

```bash
# Check all pods
kubectl get pods -l app=wealth-intel

# Check services
kubectl get svc -l app=wealth-intel

# Check HPA
kubectl get hpa

# Get nginx LoadBalancer IP
kubectl get svc nginx
```

## Configuration

### Image Registry

Update the image references in deployment manifests:

```yaml
# In k8s/deployments/fastapi-backend.yaml and celery-worker.yaml
image: your-registry.com/wealth-intel/backend:latest

# In k8s/deployments/nextjs-frontend.yaml
image: your-registry.com/wealth-intel/frontend:latest
```

### Storage Class

If your cluster uses a different storage class:

```bash
# List available storage classes
kubectl get storageclass

# Update PVC manifests
# Change storageClassName in k8s/pvcs/*.yaml
```

### Resource Limits

Adjust resource requests/limits based on your cluster capacity:

```yaml
resources:
  requests:
    memory: "512Mi"
    cpu: "500m"
  limits:
    memory: "2Gi"
    cpu: "2000m"
```

## Scaling

### Manual Scaling

```bash
# Scale FastAPI backend
kubectl scale deployment fastapi-backend --replicas=3

# Scale Celery workers
kubectl scale deployment celery-worker --replicas=5

# Scale Next.js frontend
kubectl scale deployment nextjs-frontend --replicas=3
```

### Auto-Scaling

Celery workers auto-scale based on:
- CPU utilization (target: 70%)
- Memory utilization (target: 80%)
- Celery queue depth (requires Prometheus Adapter)

Min replicas: 2  
Max replicas: 10

## Monitoring

### Check Pod Status

```bash
# All pods
kubectl get pods -l app=wealth-intel

# Specific component
kubectl get pods -l component=fastapi-backend

# Pod logs
kubectl logs -f deployment/fastapi-backend

# Celery worker logs
kubectl logs -f deployment/celery-worker
```

### Check HPA Status

```bash
# HPA metrics
kubectl get hpa celery-worker-hpa

# Detailed HPA info
kubectl describe hpa celery-worker-hpa
```

### Access Services

```bash
# Get nginx LoadBalancer IP
NGINX_IP=$(kubectl get svc nginx -o jsonpath='{.status.loadBalancer.ingress[0].ip}')

# Access application
curl https://$NGINX_IP

# Port-forward for local access
kubectl port-forward svc/nginx 8080:80
```

## Database Migrations

Run Alembic migrations after deploying PostgreSQL:

```bash
# Get FastAPI pod name
POD=$(kubectl get pod -l component=fastapi-backend -o jsonpath='{.items[0].metadata.name}')

# Run migrations
kubectl exec -it $POD -- alembic upgrade head
```

## Troubleshooting

### Pods Not Starting

```bash
# Check pod events
kubectl describe pod <pod-name>

# Check logs
kubectl logs <pod-name>

# Check resource constraints
kubectl top nodes
kubectl top pods
```

### Database Connection Issues

```bash
# Test PostgreSQL connectivity
kubectl run -it --rm debug --image=postgres:16-alpine --restart=Never -- \
  psql -h postgresql -U postgres -d wealth_intel

# Test Redis connectivity
kubectl run -it --rm debug --image=redis:7-alpine --restart=Never -- \
  redis-cli -h redis -a <password> ping
```

### Service Discovery Issues

```bash
# Check service endpoints
kubectl get endpoints

# Test DNS resolution
kubectl run -it --rm debug --image=busybox --restart=Never -- \
  nslookup fastapi-backend
```

## Cleanup

```bash
# Delete all resources
kubectl delete -f k8s/deployments/
kubectl delete -f k8s/services/
kubectl delete -f k8s/hpa/
kubectl delete -f k8s/configmaps/
kubectl delete -f k8s/secrets/app-secrets.yaml
kubectl delete -f k8s/pvcs/

# Or delete by label
kubectl delete all -l app=wealth-intel
kubectl delete pvc -l app=wealth-intel
kubectl delete configmap -l app=wealth-intel
kubectl delete secret -l app=wealth-intel
```

## Production Considerations

1. **TLS Certificates**: Replace self-signed certs with Let's Encrypt or commercial certs
2. **Ingress Controller**: Consider using Ingress instead of LoadBalancer for better routing
3. **Network Policies**: Implement NetworkPolicy for pod-to-pod communication restrictions
4. **Resource Quotas**: Set namespace resource quotas to prevent resource exhaustion
5. **Pod Security**: Implement PodSecurityPolicy or Pod Security Standards
6. **Backup**: Set up automated backups for PostgreSQL and ChromaDB PVCs
7. **Monitoring**: Deploy Prometheus and Grafana for comprehensive monitoring
8. **Logging**: Set up centralized logging (ELK, Loki, etc.)
9. **Secrets Management**: Use external secrets management (Vault, AWS Secrets Manager, etc.)
10. **CI/CD**: Automate deployments with GitOps (ArgoCD, Flux, etc.)

## Support

For issues or questions, refer to the main project documentation or open an issue in the repository.
