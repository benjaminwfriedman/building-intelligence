import { useState, useCallback, useRef } from 'react';
import { EditorMode, CanvasState, GraphNode, GraphEdge, Position } from '../types/graph';

interface UseCanvasResult {
  canvasState: CanvasState;
  setMode: (mode: EditorMode) => void;
  setSelectedNode: (node: GraphNode | null) => void;
  setSelectedEdge: (edge: GraphEdge | null) => void;
  setPendingEdgeSource: (node: GraphNode | null) => void;
  setScale: (scale: number) => void;
  setOffset: (offset: Position) => void;
  clearSelection: () => void;
  addPathPoint: (point: Position) => void;
  setIsDrawingPath: (isDrawing: boolean) => void;
  clearPendingPath: () => void;
}

export const useCanvas = (): UseCanvasResult => {
  const [canvasState, setCanvasState] = useState<CanvasState>({
    mode: EditorMode.SELECT,
    selectedNode: null,
    selectedEdge: null,
    pendingEdgeSource: null,
    pendingEdgePath: [],
    isDrawingPath: false,
    scale: 1,
    offset: { x: 0, y: 0 },
  });

  const setMode = useCallback((mode: EditorMode) => {
    console.log('useCanvas setMode called with:', mode);
    setCanvasState(prev => {
      console.log('Current canvas state:', prev);
      const newState = {
        ...prev,
        mode,
        selectedNode: null,
        selectedEdge: null,
        pendingEdgeSource: null,
        pendingEdgePath: [],
        isDrawingPath: false,
      };
      console.log('New canvas state:', newState);
      return newState;
    });
  }, []);

  const setSelectedNode = useCallback((node: GraphNode | null) => {
    setCanvasState(prev => ({
      ...prev,
      selectedNode: node,
      selectedEdge: null,
    }));
  }, []);

  const setSelectedEdge = useCallback((edge: GraphEdge | null) => {
    setCanvasState(prev => ({
      ...prev,
      selectedEdge: edge,
      selectedNode: null,
    }));
  }, []);

  const setPendingEdgeSource = useCallback((node: GraphNode | null) => {
    setCanvasState(prev => ({
      ...prev,
      pendingEdgeSource: node,
    }));
  }, []);

  const setScale = useCallback((scale: number) => {
    setCanvasState(prev => ({
      ...prev,
      scale,
    }));
  }, []);

  const setOffset = useCallback((offset: Position) => {
    setCanvasState(prev => ({
      ...prev,
      offset,
    }));
  }, []);

  const clearSelection = useCallback(() => {
    setCanvasState(prev => ({
      ...prev,
      selectedNode: null,
      selectedEdge: null,
      pendingEdgeSource: null,
      pendingEdgePath: [],
      isDrawingPath: false,
    }));
  }, []);

  const addPathPoint = useCallback((point: Position) => {
    setCanvasState(prev => ({
      ...prev,
      pendingEdgePath: [...prev.pendingEdgePath, point],
    }));
  }, []);

  const setIsDrawingPath = useCallback((isDrawing: boolean) => {
    setCanvasState(prev => ({
      ...prev,
      isDrawingPath: isDrawing,
    }));
  }, []);

  const clearPendingPath = useCallback(() => {
    setCanvasState(prev => ({
      ...prev,
      pendingEdgePath: [],
      isDrawingPath: false,
    }));
  }, []);

  return {
    canvasState,
    setMode,
    setSelectedNode,
    setSelectedEdge,
    setPendingEdgeSource,
    setScale,
    setOffset,
    clearSelection,
    addPathPoint,
    setIsDrawingPath,
    clearPendingPath,
  };
};