from pydantic import BaseModel
from typing import List, Dict, Optional, Any, Union
from enum import Enum

# Allow any string for component type - don't restrict to enum
# class ComponentType(str, Enum):
#     PIPE = "pipe"
#     FIXTURE = "fixture" 
#     CONNECTOR = "connector"
#     VENT = "vent"
#     VALVE = "valve"
#     FITTING = "fitting"

# Use string type instead of enum to allow custom types
ComponentType = str

# Allow any string for relationship type too
# class RelationshipType(str, Enum):
#     CONNECTS_TO = "CONNECTS_TO"
#     ABOVE = "ABOVE"
#     BELOW = "BELOW"
#     CONTAINS = "CONTAINS"
#     FLOWS_TO = "FLOWS_TO"
#     SUPPORTS = "SUPPORTS"
#     PARALLEL_TO = "PARALLEL_TO"

# Use string type instead of enum to allow custom types
RelationshipType = str

class Position(BaseModel):
    x: float
    y: float

class Dimensions(BaseModel):
    width: float
    height: float

class GraphNode(BaseModel):
    id: str
    type: ComponentType
    name: str
    properties: Dict[str, Any] = {}
    position: Optional[Position] = None
    dimensions: Optional[Dimensions] = None

class GraphEdge(BaseModel):
    id: str
    source_id: str
    target_id: str
    type: RelationshipType
    properties: Dict[str, Any] = {}
    path: Optional[List[Position]] = None

class DiagramMetadata(BaseModel):
    title: str
    diagram_type: str = ""
    scale: str = ""
    building_zone: str = ""
    floor_level: str = ""
    notes: str = ""

class GraphData(BaseModel):
    diagram_id: str
    metadata: DiagramMetadata
    nodes: List[GraphNode] = []
    edges: List[GraphEdge] = []

class SubmissionRequest(BaseModel):
    user_id: int
    building_id: int
    graph_data: GraphData
    image_base64: Optional[str] = None
    image_filename: Optional[str] = None

class NodeCreateRequest(BaseModel):
    type: ComponentType
    name: str
    properties: Dict[str, Any] = {}
    position: Position
    dimensions: Optional[Dimensions] = None

class EdgeCreateRequest(BaseModel):
    source_id: str
    target_id: str
    type: RelationshipType
    properties: Dict[str, Any] = {}
    path: Optional[List[Position]] = None

class ApiResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None

class GraphExport(BaseModel):
    diagram_id: str
    title: str
    nodes: List[Dict[str, Any]]
    relationships: List[Dict[str, Any]]
    metadata: Dict[str, Any]