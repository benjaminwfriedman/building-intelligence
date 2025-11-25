import React, { useState, useEffect, useCallback } from 'react';
import { 
  CursorArrowRaysIcon,
  PlusCircleIcon, 
  LinkIcon,
  ArrowUturnLeftIcon,
  ArrowUturnRightIcon,
  TrashIcon
} from '@heroicons/react/24/outline';

import { ImageUploader } from './components/ImageUploader';
import { ImageCanvas } from './components/ImageCanvas';
import { NodeEditor } from './components/NodeEditor';
import { EdgeEditor } from './components/EdgeEditor';
import { MetadataForm } from './components/MetadataForm';
import { SubmissionPanel } from './components/SubmissionPanel';

import { useGraph } from './hooks/useGraph';
import { useCanvas } from './hooks/useCanvas';
import { useUndoRedo } from './hooks/useUndoRedo';

import { 
  GraphData, 
  GraphNode, 
  GraphEdge, 
  EditorMode, 
  Position, 
  DiagramMetadata,
  ComponentType,
  RelationshipType,
  SubmissionData
} from './types/graph';
import { graphAPI, submissionAPI } from './utils/api';

import './App.css';

function App() {
  // State management
  const {
    graphData,
    loading: graphLoading,
    error: graphError,
    createGraph,
    updateMetadata,
    addNode,
    updateNode,
    deleteNode,
    addEdge,
    updateEdge,
    deleteEdge,
    clearGraph,
    exportGraph,
  } = useGraph();

  const {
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
  } = useCanvas();

  // Undo/Redo for graph data
  const {
    state: undoRedoGraphData,
    setState: setUndoRedoGraphData,
    undo,
    redo,
    canUndo,
    canRedo,
    reset: resetUndoRedo,
  } = useUndoRedo<GraphData | null>(null);

  // Image state
  const [imageData, setImageData] = useState<{
    url: string;
    filename: string;
    base64: string;
  } | null>(null);

  // Editor state
  const [showNodeEditor, setShowNodeEditor] = useState(false);
  const [showEdgeEditor, setShowEdgeEditor] = useState(false);
  const [editingNode, setEditingNode] = useState<GraphNode | null>(null);
  const [editingEdge, setEditingEdge] = useState<GraphEdge | null>(null);
  const [pendingNodePosition, setPendingNodePosition] = useState<Position | null>(null);
  
  // Type options
  const [componentTypes, setComponentTypes] = useState<{ value: string; label: string; }[]>([]);
  const [relationshipTypes, setRelationshipTypes] = useState<{ value: string; label: string; }[]>([]);

  // Initialize app
  useEffect(() => {
    const initialize = async () => {
      try {
        // Load type options
        const [compTypes, relTypes] = await Promise.all([
          graphAPI.getComponentTypes(),
          graphAPI.getRelationshipTypes(),
        ]);
        
        setComponentTypes(compTypes.types);
        setRelationshipTypes(relTypes.types);

        // Create initial graph
        await createGraph();
      } catch (err) {
        console.error('Failed to initialize app:', err);
      }
    };

    initialize();
  }, [createGraph]);

  // Sync graph data with undo/redo
  useEffect(() => {
    if (graphData && JSON.stringify(graphData) !== JSON.stringify(undoRedoGraphData)) {
      setUndoRedoGraphData(graphData);
    }
  }, [graphData, setUndoRedoGraphData, undoRedoGraphData]);

  // Apply undo/redo state
  useEffect(() => {
    if (undoRedoGraphData && undoRedoGraphData !== graphData) {
      // This would ideally trigger a graph update, but since we're managing
      // state through the API, we'll handle undo/redo at the action level
    }
  }, [undoRedoGraphData, graphData]);

  // Handle image upload
  const handleImageUpload = useCallback((data: { url: string; filename: string; base64: string }) => {
    if (data.url) {
      setImageData(data);
    } else {
      setImageData(null);
    }
  }, []);

  // Handle canvas click for node creation or path tracing
  const handleCanvasClick = useCallback(async (position: Position) => {
    if (canvasState.mode === EditorMode.NODE) {
      setPendingNodePosition(position);
      setEditingNode(null);
      setShowNodeEditor(true);
    } else if (canvasState.mode === EditorMode.EDGE && canvasState.pendingEdgeSource) {
      // Start or continue path tracing
      if (!canvasState.isDrawingPath) {
        console.log('Starting path trace from source node');
        setIsDrawingPath(true);
      }
      addPathPoint(position);
      console.log('Added path point:', position, 'Total points:', canvasState.pendingEdgePath.length + 1);
    }
  }, [canvasState, setIsDrawingPath, addPathPoint]);

  // Handle node click
  const handleNodeClick = useCallback(async (node: GraphNode, screenPosition: Position) => {
    if (canvasState.mode === EditorMode.SELECT) {
      setSelectedNode(node);
      setEditingNode(node);
      setShowNodeEditor(true);
    } else if (canvasState.mode === EditorMode.EDGE) {
      if (!canvasState.pendingEdgeSource) {
        // First click - set source node
        setPendingEdgeSource(node);
        console.log('Set edge source:', node.name, '- Now click along the path or directly on target node');
      } else if (canvasState.pendingEdgeSource.id !== node.id) {
        // Second click - this is the target node
        console.log('Set edge target:', node.name);
        setSelectedNode(node); // This will be the target node
        
        // Open edge editor to set relationship type and properties
        setEditingEdge(null);
        setShowEdgeEditor(true);
      }
    }
  }, [canvasState, setSelectedNode, setPendingEdgeSource, addEdge, clearPendingPath, setIsDrawingPath]);

  // Handle node drag
  const handleNodeDrag = useCallback(async (nodeId: string, position: Position) => {
    await updateNode(nodeId, { position });
  }, [updateNode]);

  // Handle edge click
  const handleEdgeClick = useCallback((edge: GraphEdge) => {
    if (canvasState.mode === EditorMode.SELECT) {
      setSelectedEdge(edge);
      setEditingEdge(edge);
      setShowEdgeEditor(true);
    }
  }, [canvasState.mode, setSelectedEdge]);

  // Handle node save
  const handleNodeSave = useCallback(async (nodeData: any) => {
    try {
      if (editingNode) {
        // Update existing node
        await updateNode(editingNode.id, nodeData);
      } else {
        // Create new node
        const newNodeData = {
          ...nodeData,
          position: pendingNodePosition!,
          dimensions: { width: 30, height: 30 },
        };
        await addNode(newNodeData);
      }
      
      setShowNodeEditor(false);
      setEditingNode(null);
      setPendingNodePosition(null);
    } catch (err) {
      console.error('Failed to save node:', err);
    }
  }, [editingNode, pendingNodePosition, updateNode, addNode]);

  // Handle path point addition
  const handlePathPoint = useCallback((position: Position) => {
    if (canvasState.mode === EditorMode.EDGE && canvasState.pendingEdgeSource && !canvasState.isDrawingPath) {
      // Start drawing path
      setIsDrawingPath(true);
      addPathPoint(position);
    } else if (canvasState.isDrawingPath) {
      // Add point to path
      addPathPoint(position);
    }
  }, [canvasState, setIsDrawingPath, addPathPoint]);

  // Handle finishing path
  const handleFinishPath = useCallback(() => {
    setIsDrawingPath(false);
  }, [setIsDrawingPath]);

  // Handle edge save
  const handleEdgeSave = useCallback(async (edgeData: any) => {
    try {
      if (editingEdge) {
        // Update existing edge
        await updateEdge(editingEdge.id, edgeData);
      } else {
        // Create new edge
        const newEdgeData = {
          type: 'CONNECTS_TO', // Default type
          properties: {},
          ...edgeData,
          source_id: canvasState.pendingEdgeSource?.id || edgeData.source_id,
          target_id: canvasState.selectedNode?.id || edgeData.target_id,
          path: canvasState.pendingEdgePath.length > 0 ? canvasState.pendingEdgePath : undefined,
        };
        await addEdge(newEdgeData);
        setPendingEdgeSource(null);
        clearPendingPath();
      }
      
      setShowEdgeEditor(false);
      setEditingEdge(null);
    } catch (err) {
      console.error('Failed to save edge:', err);
    }
  }, [editingEdge, canvasState, updateEdge, addEdge, setPendingEdgeSource, clearPendingPath]);

  // Handle submission
  const handleSubmit = useCallback(async (submissionData: SubmissionData) => {
    try {
      const result = await submissionAPI.submit(submissionData);
      if (result.success) {
        alert('Graph submitted successfully!');
      } else {
        throw new Error(result.message || 'Submission failed');
      }
    } catch (err: any) {
      alert(`Submission failed: ${err.message}`);
      throw err;
    }
  }, []);

  // Mode button styles
  const getModeButtonClass = (mode: EditorMode) => {
    const baseClass = "flex items-center px-4 py-2 rounded-md font-medium transition-colors";
    const activeClass = "bg-blue-600 text-white";
    const inactiveClass = "bg-gray-200 text-gray-700 hover:bg-gray-300";
    
    return `${baseClass} ${canvasState.mode === mode ? activeClass : inactiveClass}`;
  };

  return (
    <div className="min-h-screen bg-gray-100">
      <div className="container mx-auto p-4 space-y-6">
        {/* Header */}
        <div className="bg-white rounded-lg shadow p-4">
          <h1 className="text-2xl font-bold text-gray-900">Visual Graph Editor</h1>
          <p className="text-gray-600">Create Neo4j graphs by clicking on diagram images</p>
        </div>

        {/* Main Content */}
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          {/* Left Panel - Tools */}
          <div className="lg:col-span-1 space-y-4">
            {/* Mode Selection */}
            <div className="bg-white rounded-lg shadow p-4">
              <h3 className="font-semibold mb-3">Editor Mode</h3>
              <div className="space-y-2">
                <button
                  onClick={() => setMode(EditorMode.SELECT)}
                  className={getModeButtonClass(EditorMode.SELECT)}
                >
                  <CursorArrowRaysIcon className="w-4 h-4 mr-2" />
                  Select
                </button>
                
                <button
                  onClick={() => {
                    console.log('Add Node button clicked, current mode:', canvasState.mode);
                    console.log('About to call setMode with EditorMode.NODE:', EditorMode.NODE);
                    setMode(EditorMode.NODE);
                    console.log('setMode called, new mode should be:', EditorMode.NODE);
                  }}
                  className={getModeButtonClass(EditorMode.NODE)}
                >
                  <PlusCircleIcon className="w-4 h-4 mr-2" />
                  Add Node ({canvasState.mode})
                </button>
                
                <button
                  onClick={() => setMode(EditorMode.EDGE)}
                  className={getModeButtonClass(EditorMode.EDGE)}
                >
                  <LinkIcon className="w-4 h-4 mr-2" />
                  Add Edge
                </button>
              </div>
            </div>

            {/* Actions */}
            <div className="bg-white rounded-lg shadow p-4">
              <h3 className="font-semibold mb-3">Actions</h3>
              <div className="space-y-2">
                <button
                  onClick={() => {
                    // Simple undo - delete the last created node or edge
                    if (graphData && graphData.nodes.length > 0) {
                      const lastNode = graphData.nodes[graphData.nodes.length - 1];
                      deleteNode(lastNode.id);
                      console.log('Undid last node:', lastNode.name);
                    } else if (graphData && graphData.edges.length > 0) {
                      const lastEdge = graphData.edges[graphData.edges.length - 1];
                      deleteEdge(lastEdge.id);
                      console.log('Undid last edge');
                    }
                  }}
                  disabled={!graphData || (graphData.nodes.length === 0 && graphData.edges.length === 0)}
                  className="flex items-center w-full px-3 py-2 bg-gray-200 text-gray-700 rounded hover:bg-gray-300 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <ArrowUturnLeftIcon className="w-4 h-4 mr-2" />
                  Undo Last
                </button>
                
                <button
                  onClick={() => {
                    // Clear all nodes and edges
                    if (graphData && window.confirm('Clear all nodes and edges?')) {
                      clearGraph();
                    }
                  }}
                  disabled={!graphData || (graphData.nodes.length === 0 && graphData.edges.length === 0)}
                  className="flex items-center w-full px-3 py-2 bg-red-200 text-red-700 rounded hover:bg-red-300 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <TrashIcon className="w-4 h-4 mr-2" />
                  Clear All
                </button>
                
                <button
                  onClick={clearSelection}
                  className="flex items-center w-full px-3 py-2 bg-gray-200 text-gray-700 rounded hover:bg-gray-300"
                >
                  <TrashIcon className="w-4 h-4 mr-2" />
                  Clear Selection
                </button>

                {/* Path Drawing Controls */}
                {canvasState.mode === EditorMode.EDGE && canvasState.pendingEdgeSource && (
                  <div className="border-t pt-2 space-y-2">
                    <p className="text-sm text-gray-600 font-medium">Edge Creation:</p>
                    <p className="text-xs text-gray-500">
                      From: {canvasState.pendingEdgeSource.name}
                    </p>
                    
                    {canvasState.isDrawingPath && (
                      <>
                        <p className="text-xs text-blue-600">
                          Drawing path... ({canvasState.pendingEdgePath.length} points)
                        </p>
                        <button
                          onClick={() => {
                            handleFinishPath();
                            setEditingEdge(null);
                            setShowEdgeEditor(true);
                          }}
                          className="flex items-center w-full px-3 py-2 bg-blue-600 text-white rounded hover:bg-blue-700 text-sm"
                        >
                          Finish Path & Set Properties
                        </button>
                        <button
                          onClick={clearPendingPath}
                          className="flex items-center w-full px-3 py-2 bg-red-600 text-white rounded hover:bg-red-700 text-sm"
                        >
                          Cancel Path
                        </button>
                      </>
                    )}
                    
                    {!canvasState.isDrawingPath && canvasState.pendingEdgePath.length === 0 && (
                      <div className="space-y-1">
                        <p className="text-xs text-gray-500">
                          • Click another node for direct connection
                        </p>
                        <p className="text-xs text-gray-500">
                          • Click on diagram to start drawing path
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* Metadata Form */}
            {graphData && (
              <MetadataForm
                metadata={graphData.metadata}
                onUpdate={updateMetadata}
              />
            )}
          </div>

          {/* Center Panel - Canvas */}
          <div className="lg:col-span-2 space-y-4">
            {/* Image Upload */}
            <div className="bg-white rounded-lg shadow p-4">
              <h3 className="font-semibold mb-3">Diagram Image</h3>
              <ImageUploader
                onImageUpload={handleImageUpload}
                currentImage={imageData?.url}
              />
            </div>

            {/* Canvas */}
            {imageData && graphData && (
              <div className="bg-white rounded-lg shadow p-4">
                <h3 className="font-semibold mb-3">Graph Canvas</h3>
                <div 
                  className="mb-2 p-2 bg-yellow-100 text-sm"
                  onClick={() => console.log('Test div clicked in mode:', canvasState.mode)}
                >
                  🔧 Debug: Click me to test events (Mode: {canvasState.mode})
                </div>
                <ImageCanvas
                  imageUrl={imageData.url}
                  nodes={graphData.nodes}
                  edges={graphData.edges}
                  mode={canvasState.mode}
                  selectedNode={canvasState.selectedNode}
                  selectedEdge={canvasState.selectedEdge}
                  pendingEdgeSource={canvasState.pendingEdgeSource}
                  pendingEdgePath={canvasState.pendingEdgePath}
                  isDrawingPath={canvasState.isDrawingPath}
                  onCanvasClick={handleCanvasClick}
                  onNodeClick={handleNodeClick}
                  onNodeDrag={handleNodeDrag}
                  onEdgeClick={handleEdgeClick}
                  onPathPoint={handlePathPoint}
                  onFinishPath={handleFinishPath}
                  scale={canvasState.scale}
                  offset={canvasState.offset}
                  onScaleChange={setScale}
                  onOffsetChange={setOffset}
                />
              </div>
            )}
          </div>

          {/* Right Panel - Export & Submit */}
          <div className="lg:col-span-1">
            <SubmissionPanel
              graphData={graphData}
              imageBase64={imageData?.base64}
              imageFilename={imageData?.filename}
              onExport={exportGraph}
              onSubmit={handleSubmit}
            />
          </div>
        </div>

        {/* Error Display */}
        {graphError && (
          <div className="bg-red-50 border border-red-200 rounded-lg p-4">
            <p className="text-red-700">{graphError}</p>
          </div>
        )}

        {/* Loading Overlay */}
        {graphLoading && (
          <div className="fixed inset-0 bg-black bg-opacity-25 flex items-center justify-center z-40">
            <div className="bg-white rounded-lg p-4 shadow-lg">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto"></div>
              <p className="mt-2 text-gray-600">Loading...</p>
            </div>
          </div>
        )}
      </div>

      {/* Debug info */}
      <div className="fixed top-4 right-4 bg-black text-white p-2 text-xs rounded z-50">
        Modal: {showNodeEditor ? 'OPEN' : 'closed'} | 
        Nodes: {graphData?.nodes.length || 0} | 
        Mode: {canvasState.mode}
      </div>

      {/* Modals */}
      {showNodeEditor && (
        <NodeEditor
          node={editingNode}
          isCreating={!editingNode}
          availableTypes={componentTypes}
          onSave={handleNodeSave}
          onDelete={editingNode ? deleteNode : undefined}
          onCancel={() => {
            setShowNodeEditor(false);
            setEditingNode(null);
            setPendingNodePosition(null);
          }}
        />
      )}

      {showEdgeEditor && (
        <EdgeEditor
          edge={editingEdge}
          isCreating={!editingEdge}
          sourceNode={canvasState.pendingEdgeSource}
          targetNode={canvasState.selectedNode}
          availableTypes={relationshipTypes}
          onSave={handleEdgeSave}
          onDelete={editingEdge ? deleteEdge : undefined}
          onCancel={() => {
            setShowEdgeEditor(false);
            setEditingEdge(null);
            setPendingEdgeSource(null);
          }}
        />
      )}
    </div>
  );
}

export default App;