import React, { useRef, useState, useCallback, useEffect } from 'react';
import { Stage, Layer, Image, Circle, Line, Text } from 'react-konva';
import { GraphNode, GraphEdge, Position, EditorMode } from '../types/graph';

interface ImageCanvasProps {
  imageUrl: string | null;
  nodes: GraphNode[];
  edges: GraphEdge[];
  mode: EditorMode;
  selectedNode: GraphNode | null;
  selectedEdge: GraphEdge | null;
  pendingEdgeSource: GraphNode | null;
  pendingEdgePath: Position[];
  isDrawingPath: boolean;
  onCanvasClick: (position: Position) => void;
  onNodeClick: (node: GraphNode, position: Position) => void;
  onNodeDrag: (nodeId: string, position: Position) => void;
  onEdgeClick: (edge: GraphEdge) => void;
  onPathPoint: (position: Position) => void;
  onFinishPath: () => void;
  scale: number;
  offset: Position;
  onScaleChange: (scale: number) => void;
  onOffsetChange: (offset: Position) => void;
}

export const ImageCanvas: React.FC<ImageCanvasProps> = ({
  imageUrl,
  nodes,
  edges,
  mode,
  selectedNode,
  selectedEdge,
  pendingEdgeSource,
  pendingEdgePath,
  isDrawingPath,
  onCanvasClick,
  onNodeClick,
  onNodeDrag,
  onEdgeClick,
  onPathPoint,
  onFinishPath,
  scale,
  offset,
  onScaleChange,
  onOffsetChange,
}) => {
  const stageRef = useRef<any>(null);
  const [backgroundImage, setBackgroundImage] = useState<HTMLImageElement | null>(null);
  const [stageSize, setStageSize] = useState({ width: 800, height: 600 });

  // Load background image
  useEffect(() => {
    if (imageUrl) {
      const img = new window.Image();
      img.crossOrigin = 'anonymous';
      img.onload = () => {
        console.log('Image loaded:', img.width, 'x', img.height);
        setBackgroundImage(img);
        
        // Use original image dimensions for the stage
        // This creates a 1:1 mapping between stage coordinates and image pixels
        setStageSize({ width: img.width, height: img.height });
        
        console.log('Stage size set to original image size:', img.width, 'x', img.height);
      };
      img.src = imageUrl;
    }
  }, [imageUrl]);

  // Handle stage click
  const handleStageClick = useCallback((e: any) => {
    // Don't handle clicks on nodes or edges unless we're drawing a path
    if (e.target !== e.target.getStage() && e.target.getClassName() !== 'Image') {
      if (!isDrawingPath) return;
    }

    const stage = e.target.getStage();
    const pointer = stage.getPointerPosition();
    if (pointer) {
      // Use getRelativePointerPosition to handle transforms automatically
      const relativePos = stage.getRelativePointerPosition();
      
      console.log('Click conversion:', {
        absolutePointer: pointer,
        relativePointer: relativePos,
        scale, 
        offset
      });
      
      if (mode === EditorMode.EDGE && isDrawingPath) {
        onPathPoint({ x: relativePos.x, y: relativePos.y });
      } else {
        onCanvasClick({ x: relativePos.x, y: relativePos.y });
      }
    }
  }, [offset, scale, onCanvasClick, onPathPoint, mode, isDrawingPath]);

  // Handle double-click to finish path
  const handleStageDoubleClick = useCallback((e: any) => {
    if (mode === EditorMode.EDGE && isDrawingPath) {
      e.evt.preventDefault();
      onFinishPath();
    }
  }, [mode, isDrawingPath, onFinishPath]);

  // Handle wheel zoom
  const handleWheel = useCallback((e: any) => {
    e.evt.preventDefault();
    
    const stage = e.target.getStage();
    const pointer = stage.getPointerPosition();
    const scaleBy = 1.1;
    const oldScale = scale;
    
    let newScale = e.evt.deltaY > 0 ? oldScale / scaleBy : oldScale * scaleBy;
    newScale = Math.max(0.1, Math.min(5, newScale)); // Clamp between 0.1 and 5
    
    if (pointer) {
      const mousePointTo = {
        x: (pointer.x - offset.x) / oldScale,
        y: (pointer.y - offset.y) / oldScale,
      };
      
      const newOffset = {
        x: pointer.x - mousePointTo.x * newScale,
        y: pointer.y - mousePointTo.y * newScale,
      };
      
      onScaleChange(newScale);
      onOffsetChange(newOffset);
    }
  }, [scale, offset, onScaleChange, onOffsetChange]);

  // Handle stage drag
  const handleStageDragEnd = useCallback((e: any) => {
    onOffsetChange(e.target.position());
  }, [onOffsetChange]);

  // Get node color based on type and selection
  const getNodeColor = useCallback((node: GraphNode) => {
    const typeColors: Record<string, string> = {
      pipe: '#3b82f6',      // Blue
      valve: '#ef4444',     // Red
      fixture: '#10b981',   // Green
      fitting: '#f59e0b',   // Yellow
      connector: '#8b5cf6', // Purple
      vent: '#06b6d4',      // Cyan
    };
    
    const baseColor = typeColors[node.type as string] || '#6b7280';
    
    if (selectedNode?.id === node.id) {
      return '#dc2626'; // Red for selected
    }
    if (pendingEdgeSource?.id === node.id) {
      return '#059669'; // Green for edge source
    }
    
    return baseColor;
  }, [selectedNode, pendingEdgeSource]);

  // Get edge color based on selection
  const getEdgeColor = useCallback((edge: GraphEdge) => {
    if (selectedEdge?.id === edge.id) {
      return '#dc2626'; // Red for selected
    }
    return '#4b5563'; // Gray for normal
  }, [selectedEdge]);

  // Find node by ID
  const findNode = useCallback((nodeId: string): GraphNode | undefined => {
    return nodes.find(n => n.id === nodeId);
  }, [nodes]);

  // Calculate edge path
  const getEdgePath = useCallback((edge: GraphEdge): number[] | null => {
    if (edge.path && edge.path.length > 0) {
      // Use the custom drawn path
      const pathPoints: number[] = [];
      edge.path.forEach(point => {
        pathPoints.push(point.x);
        pathPoints.push(point.y);
      });
      return pathPoints;
    } else {
      // Fallback to direct line between nodes
      const sourceNode = findNode(edge.source_id);
      const targetNode = findNode(edge.target_id);
      
      if (!sourceNode || !targetNode) return null;
      
      return [sourceNode.position.x, sourceNode.position.y, targetNode.position.x, targetNode.position.y];
    }
  }, [findNode]);

  // Get pending path points for rendering
  const getPendingPathPoints = useCallback((): number[] => {
    if (pendingEdgePath.length === 0) return [];
    
    const pathPoints: number[] = [];
    pendingEdgePath.forEach(point => {
      pathPoints.push(point.x);
      pathPoints.push(point.y);
    });
    return pathPoints;
  }, [pendingEdgePath]);

  return (
    <div className="relative border rounded-lg overflow-auto bg-gray-50 max-h-[600px]">
      {/* Debug overlay */}
      <div 
        className="absolute top-0 left-0 w-full h-full z-10 pointer-events-none"
        style={{
          background: mode === EditorMode.NODE ? 'rgba(0,255,0,0.1)' : 'transparent',
          border: mode === EditorMode.NODE ? '2px dashed green' : 'none'
        }}
      >
        <div className="absolute top-2 left-2 bg-black text-white px-2 py-1 text-xs rounded">
          Mode: {mode}
        </div>
      </div>
      
      <Stage
        ref={stageRef}
        width={stageSize.width}
        height={stageSize.height}
        scaleX={scale}
        scaleY={scale}
        x={offset.x}
        y={offset.y}
        onClick={handleStageClick}
        onDblClick={handleStageDoubleClick}
        onWheel={handleWheel}
        onDragEnd={handleStageDragEnd}
        draggable={mode === EditorMode.SELECT && !isDrawingPath}
        className="cursor-crosshair"
        listening={true}
      >
        <Layer>
          {/* Background Image */}
          {backgroundImage && (
            <Image
              image={backgroundImage}
              width={backgroundImage.width}
              height={backgroundImage.height}
            />
          )}
          
          {/* Edges */}
          {edges.map(edge => {
            const path = getEdgePath(edge);
            console.log('Rendering edge:', edge.id, 'with path:', path, 'custom path points:', edge.path?.length || 0);
            if (!path) return null;
            
            return (
              <Line
                key={edge.id}
                points={path}
                stroke={getEdgeColor(edge)}
                strokeWidth={selectedEdge?.id === edge.id ? 3 : 2}
                onClick={() => onEdgeClick(edge)}
                perfectDrawEnabled={false}
              />
            );
          })}
          
          {/* Pending Path (while drawing) */}
          {isDrawingPath && pendingEdgePath.length > 0 && (
            <Line
              points={getPendingPathPoints()}
              stroke="#059669"
              strokeWidth={3}
              dash={[5, 5]}
              perfectDrawEnabled={false}
            />
          )}
          
          {/* Path Points (while drawing) */}
          {isDrawingPath && pendingEdgePath.map((point, index) => (
            <Circle
              key={`path-point-${index}`}
              x={point.x}
              y={point.y}
              radius={3}
              fill="#059669"
              perfectDrawEnabled={false}
            />
          ))}
          
          {/* Nodes */}
          {nodes.map(node => (
            <React.Fragment key={node.id}>
              <Circle
                x={node.position.x}
                y={node.position.y}
                radius={(node.dimensions?.width || 30) / 2}
                fill={getNodeColor(node)}
                stroke={selectedNode?.id === node.id ? '#ffffff' : '#000000'}
                strokeWidth={selectedNode?.id === node.id ? 3 : 1}
                onClick={(e) => {
                  e.cancelBubble = true;
                  e.evt.stopPropagation();
                  console.log('Node clicked:', node.name);
                  onNodeClick(node, { x: e.evt.clientX, y: e.evt.clientY });
                }}
                onDragEnd={(e) => {
                  // Convert dragged position back to image coordinates
                  const newX = e.target.x();
                  const newY = e.target.y();
                  onNodeDrag(node.id, { x: newX, y: newY });
                }}
                draggable={mode === EditorMode.SELECT}
                perfectDrawEnabled={false}
              />
              
              {/* Node Label */}
              <Text
                x={node.position.x - 25}
                y={node.position.y + 25}
                text={node.name}
                fontSize={12}
                fill="#000000"
                width={50}
                align="center"
                perfectDrawEnabled={false}
                listening={false}
              />
            </React.Fragment>
          ))}
        </Layer>
      </Stage>
      
      {/* Mode Indicator */}
      <div className="absolute top-2 left-2 bg-white px-3 py-1 rounded shadow text-sm font-medium">
        Mode: {mode.charAt(0).toUpperCase() + mode.slice(1)}
      </div>
      
      {/* Instructions */}
      <div className="absolute bottom-2 right-2 bg-white px-3 py-2 rounded shadow text-xs max-w-xs">
        {mode === EditorMode.SELECT && "Select and drag nodes/edges"}
        {mode === EditorMode.NODE && "Click anywhere to create a node"}
        {mode === EditorMode.EDGE && !pendingEdgeSource && "Click a node to start drawing edge"}
        {mode === EditorMode.EDGE && pendingEdgeSource && !isDrawingPath && "Click another node or start drawing path"}
        {isDrawingPath && "Click to draw path, double-click to finish"}
      </div>
      
      {/* Scale Info */}
      <div className="absolute top-2 right-2 bg-white px-2 py-1 rounded shadow text-xs">
        {Math.round(scale * 100)}%
      </div>
    </div>
  );
};