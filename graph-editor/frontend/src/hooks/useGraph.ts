import { useState, useEffect, useCallback } from 'react';
import { GraphData, GraphNode, GraphEdge, DiagramMetadata, Position } from '../types/graph';
import { graphAPI } from '../utils/api';

interface UseGraphResult {
  graphData: GraphData | null;
  loading: boolean;
  error: string | null;
  createGraph: (diagramId?: string) => Promise<void>;
  loadGraph: (diagramId: string) => Promise<void>;
  updateMetadata: (metadata: DiagramMetadata) => Promise<void>;
  addNode: (nodeData: Omit<GraphNode, 'id'>) => Promise<string | null>;
  updateNode: (nodeId: string, updates: Partial<GraphNode>) => Promise<void>;
  deleteNode: (nodeId: string) => Promise<void>;
  addEdge: (edgeData: Omit<GraphEdge, 'id'>) => Promise<string | null>;
  updateEdge: (edgeId: string, updates: Partial<GraphEdge>) => Promise<void>;
  deleteEdge: (edgeId: string) => Promise<void>;
  clearGraph: () => Promise<void>;
  exportGraph: () => Promise<any>;
}

export const useGraph = (): UseGraphResult => {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleError = (err: any) => {
    console.error('Graph operation error:', err);
    setError(err.response?.data?.detail || err.message || 'An error occurred');
  };

  const createGraph = useCallback(async (diagramId?: string) => {
    setLoading(true);
    setError(null);
    try {
      const result = await graphAPI.create(diagramId);
      await loadGraph(result.data.diagram_id);
    } catch (err) {
      handleError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadGraph = useCallback(async (diagramId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await graphAPI.get(diagramId);
      setGraphData(data);
    } catch (err) {
      handleError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  const updateMetadata = useCallback(async (metadata: DiagramMetadata) => {
    if (!graphData) return;
    
    try {
      await graphAPI.updateMetadata(graphData.diagram_id, metadata);
      setGraphData(prev => prev ? { ...prev, metadata } : null);
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const addNode = useCallback(async (nodeData: Omit<GraphNode, 'id'>): Promise<string | null> => {
    if (!graphData) return null;

    try {
      const result = await graphAPI.createNode(graphData.diagram_id, nodeData);
      // Reload graph to get updated data
      await loadGraph(graphData.diagram_id);
      return result.data.node_id;
    } catch (err) {
      handleError(err);
      return null;
    }
  }, [graphData, loadGraph]);

  const updateNode = useCallback(async (nodeId: string, updates: Partial<GraphNode>) => {
    if (!graphData) return;

    try {
      await graphAPI.updateNode(graphData.diagram_id, nodeId, updates);
      // Update local state
      setGraphData(prev => {
        if (!prev) return null;
        return {
          ...prev,
          nodes: prev.nodes.map(node => 
            node.id === nodeId ? { ...node, ...updates } : node
          )
        };
      });
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const deleteNode = useCallback(async (nodeId: string) => {
    if (!graphData) return;

    try {
      await graphAPI.deleteNode(graphData.diagram_id, nodeId);
      // Update local state
      setGraphData(prev => {
        if (!prev) return null;
        return {
          ...prev,
          nodes: prev.nodes.filter(node => node.id !== nodeId),
          edges: prev.edges.filter(edge => 
            edge.source_id !== nodeId && edge.target_id !== nodeId
          )
        };
      });
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const addEdge = useCallback(async (edgeData: Omit<GraphEdge, 'id'>): Promise<string | null> => {
    if (!graphData) return null;

    try {
      const result = await graphAPI.createEdge(graphData.diagram_id, edgeData);
      // Reload graph to get updated data
      await loadGraph(graphData.diagram_id);
      return result.data.edge_id;
    } catch (err) {
      handleError(err);
      return null;
    }
  }, [graphData, loadGraph]);

  const updateEdge = useCallback(async (edgeId: string, updates: Partial<GraphEdge>) => {
    if (!graphData) return;

    try {
      await graphAPI.updateEdge(graphData.diagram_id, edgeId, updates);
      // Update local state
      setGraphData(prev => {
        if (!prev) return null;
        return {
          ...prev,
          edges: prev.edges.map(edge => 
            edge.id === edgeId ? { ...edge, ...updates } : edge
          )
        };
      });
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const deleteEdge = useCallback(async (edgeId: string) => {
    if (!graphData) return;

    try {
      await graphAPI.deleteEdge(graphData.diagram_id, edgeId);
      // Update local state
      setGraphData(prev => {
        if (!prev) return null;
        return {
          ...prev,
          edges: prev.edges.filter(edge => edge.id !== edgeId)
        };
      });
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const clearGraph = useCallback(async () => {
    if (!graphData) return;

    try {
      await graphAPI.clear(graphData.diagram_id);
      setGraphData(prev => prev ? { ...prev, nodes: [], edges: [] } : null);
    } catch (err) {
      handleError(err);
    }
  }, [graphData]);

  const exportGraph = useCallback(async () => {
    if (!graphData) return null;

    try {
      return await graphAPI.export(graphData.diagram_id);
    } catch (err) {
      handleError(err);
      return null;
    }
  }, [graphData]);

  return {
    graphData,
    loading,
    error,
    createGraph,
    loadGraph,
    updateMetadata,
    addNode,
    updateNode,
    deleteNode,
    addEdge,
    updateEdge,
    deleteEdge,
    clearGraph,
    exportGraph,
  };
};