import axios from 'axios';
import { GraphData, GraphNode, GraphEdge, DiagramMetadata, ComponentType, RelationshipType, SubmissionData } from '../types/graph';

const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:8001';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

// Graph Management
export const graphAPI = {
  create: async (diagramId?: string) => {
    const response = await api.post('/api/graphs/create', { diagram_id: diagramId });
    return response.data;
  },

  get: async (diagramId: string): Promise<GraphData> => {
    const response = await api.get(`/api/graphs/${diagramId}`);
    return response.data;
  },

  updateMetadata: async (diagramId: string, metadata: DiagramMetadata) => {
    const response = await api.put(`/api/graphs/${diagramId}/metadata`, metadata);
    return response.data;
  },

  createNode: async (diagramId: string, nodeData: Omit<GraphNode, 'id'>) => {
    const response = await api.post(`/api/graphs/${diagramId}/nodes`, nodeData);
    return response.data;
  },

  updateNode: async (diagramId: string, nodeId: string, updates: Partial<GraphNode>) => {
    const response = await api.put(`/api/graphs/${diagramId}/nodes/${nodeId}`, updates);
    return response.data;
  },

  deleteNode: async (diagramId: string, nodeId: string) => {
    const response = await api.delete(`/api/graphs/${diagramId}/nodes/${nodeId}`);
    return response.data;
  },

  createEdge: async (diagramId: string, edgeData: Omit<GraphEdge, 'id'>) => {
    const response = await api.post(`/api/graphs/${diagramId}/edges`, edgeData);
    return response.data;
  },

  updateEdge: async (diagramId: string, edgeId: string, updates: Partial<GraphEdge>) => {
    const response = await api.put(`/api/graphs/${diagramId}/edges/${edgeId}`, updates);
    return response.data;
  },

  deleteEdge: async (diagramId: string, edgeId: string) => {
    const response = await api.delete(`/api/graphs/${diagramId}/edges/${edgeId}`);
    return response.data;
  },

  export: async (diagramId: string) => {
    const response = await api.get(`/api/graphs/${diagramId}/export`);
    return response.data;
  },

  clear: async (diagramId: string) => {
    const response = await api.delete(`/api/graphs/${diagramId}/clear`);
    return response.data;
  },

  list: async () => {
    const response = await api.get('/api/graphs/');
    return response.data;
  },

  getComponentTypes: async () => {
    const response = await api.get('/api/graphs/types/components');
    return response.data;
  },

  getRelationshipTypes: async () => {
    const response = await api.get('/api/graphs/types/relationships');
    return response.data;
  },
};

// Image Upload
export const imageAPI = {
  upload: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/api/upload-image', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
};

// Submission
export const submissionAPI = {
  submit: async (submissionData: SubmissionData) => {
    const response = await api.post('/api/submit/graph', submissionData);
    return response.data;
  },

  getUsersAndBuildings: async () => {
    const response = await api.get('/api/submit/users-buildings');
    return response.data;
  },
};

export default api;