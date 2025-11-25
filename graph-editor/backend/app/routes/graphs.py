from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from ..models import (
    GraphData, NodeCreateRequest, EdgeCreateRequest, 
    DiagramMetadata, ApiResponse, ComponentType, RelationshipType
)
from ..services.graph_service import graph_service

router = APIRouter(prefix="/api/graphs", tags=["graphs"])

@router.post("/create")
async def create_graph(diagram_id: str = None) -> ApiResponse:
    """Create a new graph."""
    try:
        graph_id = graph_service.create_graph(diagram_id)
        return ApiResponse(
            success=True,
            message="Graph created successfully",
            data={"diagram_id": graph_id}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{diagram_id}")
async def get_graph(diagram_id: str) -> GraphData:
    """Get graph data by ID."""
    graph = graph_service.get_graph(diagram_id)
    if not graph:
        raise HTTPException(status_code=404, detail="Graph not found")
    return graph

@router.put("/{diagram_id}/metadata")
async def update_metadata(diagram_id: str, metadata: DiagramMetadata) -> ApiResponse:
    """Update graph metadata."""
    success = graph_service.update_metadata(diagram_id, metadata.model_dump())
    if not success:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return ApiResponse(
        success=True,
        message="Metadata updated successfully"
    )

@router.post("/{diagram_id}/nodes")
async def create_node(diagram_id: str, node_request: NodeCreateRequest) -> ApiResponse:
    """Create a new node in the graph."""
    node_id = graph_service.add_node(diagram_id, node_request)
    if not node_id:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return ApiResponse(
        success=True,
        message="Node created successfully",
        data={"node_id": node_id}
    )

@router.put("/{diagram_id}/nodes/{node_id}")
async def update_node(diagram_id: str, node_id: str, updates: Dict[str, Any]) -> ApiResponse:
    """Update a node in the graph."""
    success = graph_service.update_node(diagram_id, node_id, updates)
    if not success:
        raise HTTPException(status_code=404, detail="Graph or node not found")
    
    return ApiResponse(
        success=True,
        message="Node updated successfully"
    )

@router.delete("/{diagram_id}/nodes/{node_id}")
async def delete_node(diagram_id: str, node_id: str) -> ApiResponse:
    """Delete a node and all connected edges."""
    success = graph_service.delete_node(diagram_id, node_id)
    if not success:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return ApiResponse(
        success=True,
        message="Node deleted successfully"
    )

@router.post("/{diagram_id}/edges")
async def create_edge(diagram_id: str, edge_request: EdgeCreateRequest) -> ApiResponse:
    """Create a new edge in the graph."""
    edge_id = graph_service.add_edge(diagram_id, edge_request)
    if not edge_id:
        raise HTTPException(status_code=400, detail="Failed to create edge - check that both nodes exist")
    
    return ApiResponse(
        success=True,
        message="Edge created successfully",
        data={"edge_id": edge_id}
    )

@router.put("/{diagram_id}/edges/{edge_id}")
async def update_edge(diagram_id: str, edge_id: str, updates: Dict[str, Any]) -> ApiResponse:
    """Update an edge in the graph."""
    success = graph_service.update_edge(diagram_id, edge_id, updates)
    if not success:
        raise HTTPException(status_code=404, detail="Graph or edge not found")
    
    return ApiResponse(
        success=True,
        message="Edge updated successfully"
    )

@router.delete("/{diagram_id}/edges/{edge_id}")
async def delete_edge(diagram_id: str, edge_id: str) -> ApiResponse:
    """Delete an edge from the graph."""
    success = graph_service.delete_edge(diagram_id, edge_id)
    if not success:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return ApiResponse(
        success=True,
        message="Edge deleted successfully"
    )

@router.get("/{diagram_id}/export")
async def export_graph(diagram_id: str):
    """Export graph to Neo4j JSON format."""
    export_data = graph_service.export_graph(diagram_id)
    if not export_data:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return export_data

@router.delete("/{diagram_id}/clear")
async def clear_graph(diagram_id: str) -> ApiResponse:
    """Clear all nodes and edges from the graph."""
    success = graph_service.clear_graph(diagram_id)
    if not success:
        raise HTTPException(status_code=404, detail="Graph not found")
    
    return ApiResponse(
        success=True,
        message="Graph cleared successfully"
    )

@router.get("/")
async def list_graphs() -> Dict[str, Any]:
    """List all active graphs."""
    graph_ids = graph_service.list_graphs()
    graphs = []
    
    for graph_id in graph_ids:
        graph = graph_service.get_graph(graph_id)
        if graph:
            graphs.append({
                "diagram_id": graph_id,
                "title": graph.metadata.title,
                "node_count": len(graph.nodes),
                "edge_count": len(graph.edges)
            })
    
    return {
        "graphs": graphs,
        "total": len(graphs)
    }

@router.get("/types/components")
async def get_component_types():
    """Get common component types as suggestions."""
    common_types = [
        "pipe", "fixture", "connector", "vent", "valve", "fitting",
        "pump", "boiler", "tank", "heater", "filter", "meter"
    ]
    return {
        "types": [{"value": t, "label": t.replace("_", " ").title()} for t in common_types]
    }

@router.get("/types/relationships")
async def get_relationship_types():
    """Get common relationship types as suggestions."""
    common_types = [
        "CONNECTS_TO", "ABOVE", "BELOW", "CONTAINS", "FLOWS_TO", "SUPPORTS", "PARALLEL_TO",
        "FEEDS_INTO", "DRAINS_TO", "UPSTREAM_OF", "DOWNSTREAM_OF"
    ]
    return {
        "types": [{"value": t, "label": t.replace("_", " ").title()} for t in common_types]
    }