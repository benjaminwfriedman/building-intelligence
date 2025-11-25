import uuid
from typing import Dict, List, Optional
from ..models import GraphData, GraphNode, GraphEdge, NodeCreateRequest, EdgeCreateRequest, GraphExport

class GraphService:
    def __init__(self):
        # In-memory storage for active graphs (in production, use Redis or database)
        self.active_graphs: Dict[str, GraphData] = {}
    
    def create_graph(self, diagram_id: Optional[str] = None) -> str:
        """Create a new graph and return its ID."""
        if diagram_id is None:
            diagram_id = str(uuid.uuid4())
        
        from ..models import DiagramMetadata
        
        graph_data = GraphData(
            diagram_id=diagram_id,
            metadata=DiagramMetadata(title="Untitled Diagram"),
            nodes=[],
            edges=[]
        )
        
        self.active_graphs[diagram_id] = graph_data
        return diagram_id
    
    def get_graph(self, diagram_id: str) -> Optional[GraphData]:
        """Get a graph by ID."""
        return self.active_graphs.get(diagram_id)
    
    def update_metadata(self, diagram_id: str, metadata_updates: Dict) -> bool:
        """Update graph metadata."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        for key, value in metadata_updates.items():
            if hasattr(graph.metadata, key):
                setattr(graph.metadata, key, value)
        
        return True
    
    def add_node(self, diagram_id: str, node_request: NodeCreateRequest) -> Optional[str]:
        """Add a node to the graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return None
        
        node_id = f"node_{len(graph.nodes) + 1:03d}"
        
        node = GraphNode(
            id=node_id,
            type=node_request.type,
            name=node_request.name,
            properties=node_request.properties,
            position=node_request.position,
            dimensions=node_request.dimensions or {"width": 30, "height": 30}
        )
        
        graph.nodes.append(node)
        return node_id
    
    def update_node(self, diagram_id: str, node_id: str, updates: Dict) -> bool:
        """Update a node in the graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        for node in graph.nodes:
            if node.id == node_id:
                for key, value in updates.items():
                    if key == "position":
                        from ..models import Position
                        node.position = Position(**value)
                    elif key == "dimensions":
                        from ..models import Dimensions
                        node.dimensions = Dimensions(**value)
                    elif hasattr(node, key):
                        setattr(node, key, value)
                return True
        
        return False
    
    def delete_node(self, diagram_id: str, node_id: str) -> bool:
        """Delete a node and all connected edges."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        # Remove the node
        graph.nodes = [node for node in graph.nodes if node.id != node_id]
        
        # Remove connected edges
        graph.edges = [
            edge for edge in graph.edges 
            if edge.source_id != node_id and edge.target_id != node_id
        ]
        
        return True
    
    def add_edge(self, diagram_id: str, edge_request: EdgeCreateRequest) -> Optional[str]:
        """Add an edge to the graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return None
        
        # Validate that both nodes exist
        node_ids = {node.id for node in graph.nodes}
        if edge_request.source_id not in node_ids or edge_request.target_id not in node_ids:
            return None
        
        edge_id = f"edge_{len(graph.edges) + 1:03d}"
        
        edge = GraphEdge(
            id=edge_id,
            source_id=edge_request.source_id,
            target_id=edge_request.target_id,
            type=edge_request.type,
            properties=edge_request.properties,
            path=edge_request.path
        )
        
        graph.edges.append(edge)
        return edge_id
    
    def update_edge(self, diagram_id: str, edge_id: str, updates: Dict) -> bool:
        """Update an edge in the graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        for edge in graph.edges:
            if edge.id == edge_id:
                for key, value in updates.items():
                    if hasattr(edge, key):
                        setattr(edge, key, value)
                return True
        
        return False
    
    def delete_edge(self, diagram_id: str, edge_id: str) -> bool:
        """Delete an edge from the graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        graph.edges = [edge for edge in graph.edges if edge.id != edge_id]
        return True
    
    def export_graph(self, diagram_id: str) -> Optional[GraphExport]:
        """Export graph data to the Neo4j JSON format."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return None
        
        # Convert nodes to the expected format
        nodes = []
        for node in graph.nodes:
            node_data = {
                "id": node.id,
                "type": node.type,  # Now just a string, no .value needed
                "name": node.name,
                "properties": node.properties
            }
            
            if node.position:
                node_data["position"] = {"x": node.position.x, "y": node.position.y}
            
            if node.dimensions:
                node_data["dimensions"] = {"width": node.dimensions.width, "height": node.dimensions.height}
            
            nodes.append(node_data)
        
        # Convert edges to relationships
        relationships = []
        for edge in graph.edges:
            rel_data = {
                "source_id": edge.source_id,
                "target_id": edge.target_id,
                "type": edge.type,  # Now just a string, no .value needed
                "properties": edge.properties
            }
            
            # Include path data if available
            if edge.path:
                rel_data["path"] = [{"x": p.x, "y": p.y} for p in edge.path]
            
            relationships.append(rel_data)
        
        # Convert metadata
        metadata = {
            "diagram_type": graph.metadata.diagram_type,
            "scale": graph.metadata.scale,
            "building_zone": graph.metadata.building_zone,
            "floor_level": graph.metadata.floor_level,
            "notes": graph.metadata.notes
        }
        
        return GraphExport(
            diagram_id=graph.diagram_id,
            title=graph.metadata.title,
            nodes=nodes,
            relationships=relationships,
            metadata=metadata
        )
    
    def clear_graph(self, diagram_id: str) -> bool:
        """Clear all nodes and edges from a graph."""
        graph = self.active_graphs.get(diagram_id)
        if not graph:
            return False
        
        graph.nodes.clear()
        graph.edges.clear()
        return True
    
    def list_graphs(self) -> List[str]:
        """List all active graph IDs."""
        return list(self.active_graphs.keys())

# Global service instance
graph_service = GraphService()