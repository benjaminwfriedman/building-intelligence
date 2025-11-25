// Allow any string for component types
export type ComponentType = string;

// Allow any string for relationship types  
export type RelationshipType = string;

export interface Position {
  x: number;
  y: number;
}

export interface Dimensions {
  width: number;
  height: number;
}

export interface GraphNode {
  id: string;
  type: ComponentType;
  name: string;
  properties: Record<string, any>;
  position: Position;
  dimensions?: Dimensions;
}

export interface GraphEdge {
  id: string;
  source_id: string;
  target_id: string;
  type: RelationshipType;
  properties: Record<string, any>;
  path?: Position[]; // Multi-line path points
}

export interface DiagramMetadata {
  title: string;
  diagram_type: string;
  scale: string;
  building_zone: string;
  floor_level: string;
  notes: string;
}

export interface GraphData {
  diagram_id: string;
  metadata: DiagramMetadata;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export enum EditorMode {
  SELECT = "select",
  NODE = "node",
  EDGE = "edge",
}

export interface CanvasState {
  mode: EditorMode;
  selectedNode: GraphNode | null;
  selectedEdge: GraphEdge | null;
  pendingEdgeSource: GraphNode | null;
  pendingEdgePath: Position[];
  isDrawingPath: boolean;
  scale: number;
  offset: Position;
}

export interface User {
  id: number;
  username: string;
  email: string;
}

export interface Building {
  id: number;
  name: string;
  address: string;
}

export interface SubmissionData {
  user_id: number;
  building_id: number;
  graph_data: GraphData;
  image_base64?: string;
  image_filename?: string;
}