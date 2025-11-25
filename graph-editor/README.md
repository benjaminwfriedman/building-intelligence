# Visual Graph Editor

A web application for creating Neo4j graph JSON files by visually clicking on diagram images.

## Features

- **Interactive Canvas**: Click on diagram images to create nodes and edges
- **Dual Modes**: Toggle between node creation and edge creation
- **Property Editor**: Add custom properties to nodes and relationships
- **Visual Feedback**: See nodes and edges overlaid on your diagram
- **Undo/Redo**: Full history support with keyboard shortcuts
- **Integration**: Submit directly to Neo4j and your building intelligence application

## Architecture

- **Frontend**: React + TypeScript with interactive canvas
- **Backend**: FastAPI for graph management and submission
- **Integration**: Connects to existing Neo4j Aura and K8s application

## Quick Start

### Local Development

1. **Start Backend**:
   ```bash
   cd backend
   pip install -r requirements.txt
   uvicorn app.main:app --reload --port 8001
   ```

2. **Start Frontend**:
   ```bash
   cd frontend
   npm install
   npm start
   ```

3. **Open**: http://localhost:3000

### Docker Development

```bash
docker-compose up --build
```

### Kubernetes Deployment

```bash
kubectl apply -f k8s/
```

## Usage

1. **Upload Image**: Select a diagram image file
2. **Set Metadata**: Enter diagram title and type
3. **Create Nodes**: Switch to node mode, click on image, fill properties
4. **Create Edges**: Switch to edge mode, click two nodes, set relationship
5. **Edit/Delete**: Click existing elements to modify or delete
6. **Submit**: Choose user/building and submit to system

## Integration

The application integrates with your existing:
- Neo4j Aura instance (for graph storage)
- Building Intelligence K8s application (for image and metadata)
- User/Building management system

## Development

See individual README files in `frontend/` and `backend/` directories for detailed development instructions.