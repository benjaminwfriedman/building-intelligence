# Visual Graph Editor Deployment Guide

This guide covers deploying the Visual Graph Editor application both locally and to Kubernetes.

## Overview

The Visual Graph Editor consists of:
- **Frontend**: React application with interactive canvas
- **Backend**: FastAPI server for graph management and submission
- **Integration**: Connects to your existing Neo4j Aura and building intelligence application

## Local Development

### Prerequisites

- Node.js 18+ and npm
- Python 3.11+ and pip
- Docker (optional)

### Quick Start

1. **Clone and setup**:
   ```bash
   cd graph-editor
   ```

2. **Start Backend**:
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8001
   ```

3. **Start Frontend** (in new terminal):
   ```bash
   cd frontend
   npm install
   npm start
   ```

4. **Access**: http://localhost:3000

### Docker Development

```bash
# Start both frontend and backend
docker-compose up --build

# Access at http://localhost:3000
```

## Production Deployment

### Docker Images

Build and push images to your container registry:

```bash
# Backend
cd backend
docker build -t your-registry.azurecr.io/graph-editor-backend:latest .
docker push your-registry.azurecr.io/graph-editor-backend:latest

# Frontend  
cd frontend
docker build -t your-registry.azurecr.io/graph-editor-frontend:latest .
docker push your-registry.azurecr.io/graph-editor-frontend:latest
```

### Kubernetes Deployment

#### Prerequisites

- Kubernetes cluster
- kubectl configured
- NGINX Ingress Controller
- cert-manager (for SSL)

#### Configuration

1. **Update domains and registries**:
   ```bash
   # Edit these files with your values:
   # - k8s/ingress.yaml: Replace 'your-domain.com'
   # - k8s/backend-deployment.yaml: Replace registry URLs
   # - k8s/frontend-deployment.yaml: Replace registry URLs
   # - k8s/configmap.yaml: Update API URLs
   ```

2. **Deploy**:
   ```bash
   cd k8s
   ./deploy.sh
   ```

   Or manually:
   ```bash
   kubectl apply -f namespace.yaml
   kubectl apply -f configmap.yaml
   kubectl apply -f backend-deployment.yaml
   kubectl apply -f frontend-deployment.yaml
   kubectl apply -f ingress.yaml
   ```

#### Monitoring

```bash
# Check pod status
kubectl get pods -n graph-editor

# View logs
kubectl logs -f deployment/graph-editor-backend -n graph-editor
kubectl logs -f deployment/graph-editor-frontend -n graph-editor

# Check services
kubectl get svc -n graph-editor

# Check ingress
kubectl get ingress -n graph-editor
```

## Environment Configuration

### Backend Environment Variables

- `MAIN_APP_URL`: URL of your main building intelligence application
- `CORS_ORIGINS`: Allowed origins for CORS (comma-separated)

### Frontend Environment Variables

- `REACT_APP_API_URL`: URL of the backend API

## Integration Setup

### With Building Intelligence Application

The backend integrates with your existing application by:

1. **API Calls**: Submits images and metadata via HTTP POST to `/upload`
2. **Neo4j Integration**: Uses the `diagram_upload.py` script to submit graph data
3. **User/Building Data**: Fetches available users and buildings from your API

### Required Integration Points

Ensure your main application has these endpoints accessible:

- `POST /upload`: For image submission
- `GET /auth/users`: For user list (optional, will use mock data)
- `GET /buildings`: For building list (optional, will use mock data)

## SSL/TLS Setup

For production deployment with HTTPS:

1. **Install cert-manager**:
   ```bash
   kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.0/cert-manager.yaml
   ```

2. **Create ClusterIssuer**:
   ```yaml
   apiVersion: cert-manager.io/v1
   kind: ClusterIssuer
   metadata:
     name: letsencrypt-prod
   spec:
     acme:
       server: https://acme-v02.api.letsencrypt.org/directory
       email: your-email@example.com
       privateKeySecretRef:
         name: letsencrypt-prod
       solvers:
       - http01:
           ingress:
             class: nginx
   ```

3. **Apply**: `kubectl apply -f cluster-issuer.yaml`

## Scaling

### Horizontal Scaling

```bash
# Scale backend
kubectl scale deployment graph-editor-backend --replicas=3 -n graph-editor

# Scale frontend
kubectl scale deployment graph-editor-frontend --replicas=3 -n graph-editor
```

### Resource Limits

Update resource limits in deployment files based on your needs:

```yaml
resources:
  limits:
    memory: "1Gi"
    cpu: "500m"
  requests:
    memory: "512Mi"
    cpu: "250m"
```

## Troubleshooting

### Common Issues

1. **CORS Errors**: Update `CORS_ORIGINS` in backend configuration
2. **Image Upload Fails**: Check file size limits and backend storage
3. **API Integration Fails**: Verify `MAIN_APP_URL` and network connectivity
4. **Pod Won't Start**: Check resource limits and image pull secrets

### Debug Commands

```bash
# Describe pods for detailed info
kubectl describe pod <pod-name> -n graph-editor

# Check resource usage
kubectl top pods -n graph-editor

# Port forward for debugging
kubectl port-forward deployment/graph-editor-backend 8001:8000 -n graph-editor
```

### Logs

```bash
# Backend logs
kubectl logs -f deployment/graph-editor-backend -n graph-editor

# Frontend logs
kubectl logs -f deployment/graph-editor-frontend -n graph-editor

# Tail all logs
kubectl logs -f -l app=graph-editor-backend -n graph-editor
```

## Security Considerations

1. **Network Policies**: Restrict pod-to-pod communication
2. **RBAC**: Use service accounts with minimal permissions  
3. **Secrets**: Store sensitive data in Kubernetes secrets
4. **Image Security**: Scan images for vulnerabilities
5. **Ingress**: Use proper TLS configuration and security headers

## Backup and Recovery

1. **Graph Data**: Backed up in your Neo4j Aura instance
2. **Images**: Stored in your main application's storage system
3. **Configuration**: Version control all K8s manifests

## Performance Optimization

1. **Caching**: Enable nginx caching for static assets
2. **CDN**: Use a CDN for frontend assets
3. **Image Optimization**: Compress and optimize uploaded images
4. **Database**: Monitor Neo4j performance and optimize queries

## Updates and Maintenance

1. **Rolling Updates**: Use K8s rolling updates for zero-downtime deployments
2. **Health Checks**: Monitor application health via readiness/liveness probes
3. **Monitoring**: Set up proper monitoring and alerting
4. **Backups**: Regular backups of critical data