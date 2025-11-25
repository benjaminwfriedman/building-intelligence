#!/bin/bash

# Visual Graph Editor Deployment Script

set -e

echo "🚀 Deploying Visual Graph Editor to Kubernetes..."

# Configuration
NAMESPACE="graph-editor"
REGISTRY="${REGISTRY:-your-registry.azurecr.io}"
TAG="${TAG:-latest}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

print_status() {
    echo -e "${GREEN}✓${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

# Check if kubectl is available
if ! command -v kubectl &> /dev/null; then
    print_error "kubectl is not installed or not in PATH"
    exit 1
fi

# Check if we're connected to a cluster
if ! kubectl cluster-info &> /dev/null; then
    print_error "Not connected to a Kubernetes cluster"
    exit 1
fi

print_status "Connected to cluster: $(kubectl config current-context)"

# Create namespace if it doesn't exist
echo "📦 Creating namespace..."
kubectl apply -f namespace.yaml

# Apply ConfigMap
echo "🔧 Applying configuration..."
kubectl apply -f configmap.yaml

# Deploy backend
echo "🔨 Deploying backend..."
sed "s|your-registry.azurecr.io|$REGISTRY|g" backend-deployment.yaml | \
sed "s|:latest|:$TAG|g" | \
kubectl apply -f -

# Deploy frontend
echo "🎨 Deploying frontend..."
sed "s|your-registry.azurecr.io|$REGISTRY|g" frontend-deployment.yaml | \
sed "s|:latest|:$TAG|g" | \
kubectl apply -f -

# Apply ingress
echo "🌐 Setting up ingress..."
kubectl apply -f ingress.yaml

# Wait for deployments to be ready
echo "⏳ Waiting for deployments to be ready..."

kubectl wait --for=condition=available --timeout=300s \
    deployment/graph-editor-backend -n $NAMESPACE

kubectl wait --for=condition=available --timeout=300s \
    deployment/graph-editor-frontend -n $NAMESPACE

# Get status
echo ""
echo "📊 Deployment Status:"
kubectl get pods -n $NAMESPACE
echo ""
kubectl get services -n $NAMESPACE
echo ""
kubectl get ingress -n $NAMESPACE

print_status "Visual Graph Editor deployed successfully!"

echo ""
echo "🔗 Access URLs:"
echo "   Frontend: https://your-domain.com"
echo "   Backend API: https://your-domain.com/api"
echo ""
echo "📝 Next steps:"
echo "   1. Update your-domain.com in ingress.yaml with your actual domain"
echo "   2. Configure SSL certificates with cert-manager"
echo "   3. Update image registry URLs in deployment files"
echo "   4. Monitor logs: kubectl logs -f deployment/graph-editor-backend -n $NAMESPACE"