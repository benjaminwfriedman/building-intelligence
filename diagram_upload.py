#!/usr/bin/env python3
"""
Diagram Upload Script

A comprehensive script for uploading diagrams (images and Neo4j graphs) to the building intelligence system.
Supports both image files and JSON-defined Neo4j graphs, integrating with both Neo4j Aura and the Kubernetes application.

Usage:
    python diagram_upload.py --user-id 1 --building-id 2 --image path/to/diagram.png
    python diagram_upload.py --user-id 1 --building-id 2 --graph path/to/graph.json
    python diagram_upload.py --user-id 1 --building-id 2 --image diagram.png --graph graph.json
"""

import argparse
import json
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

# Optional dependencies
try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# Import existing modules with error handling
try:
    from database import db
    from blob_storage import blob_storage
    from scene_graph_service import SceneGraphService
    from models import SceneGraph, SceneGraphNode, SceneGraphRelationship, ComponentType, RelationshipType
    from config import Config
    HAS_CORE_MODULES = True
except ImportError as e:
    print(f"Warning: Could not import core modules: {e}")
    HAS_CORE_MODULES = False
    # Define placeholder classes when modules aren't available
    class SceneGraph:
        pass
    class SceneGraphNode:
        pass
    class SceneGraphRelationship:
        pass
    class ComponentType:
        pass
    class RelationshipType:
        pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DiagramUploader:
    """Main class for uploading diagrams to the system."""
    
    def __init__(self, user_id: int, building_id: int, api_url: Optional[str] = None):
        self.user_id = user_id
        self.building_id = building_id
        self.api_url = api_url or "http://localhost:8000"  # Default to local API
        
        if not HAS_CORE_MODULES:
            raise ImportError("Core modules not available. Please ensure all dependencies are installed.")
        
        self.scene_service = SceneGraphService()
        self.config = Config()
        
        # Validate configuration
        try:
            self.config.validate()
        except ValueError as e:
            logger.error(f"Configuration validation failed: {e}")
            raise
    
    def validate_json_graph(self, graph_data: Dict[str, Any]) -> bool:
        """Validate JSON graph structure for Neo4j upload."""
        required_fields = ['diagram_id', 'title', 'nodes', 'relationships']
        
        # Check top-level fields
        for field in required_fields:
            if field not in graph_data:
                logger.error(f"Missing required field: {field}")
                return False
        
        # Validate nodes
        if not isinstance(graph_data['nodes'], list):
            logger.error("'nodes' must be a list")
            return False
        
        for i, node in enumerate(graph_data['nodes']):
            if not self._validate_node(node, i):
                return False
        
        # Validate relationships
        if not isinstance(graph_data['relationships'], list):
            logger.error("'relationships' must be a list")
            return False
        
        for i, rel in enumerate(graph_data['relationships']):
            if not self._validate_relationship(rel, i):
                return False
        
        logger.info("JSON graph structure validation passed")
        return True
    
    def _validate_node(self, node: Dict[str, Any], index: int) -> bool:
        """Validate individual node structure."""
        required_fields = ['id', 'type', 'name']
        
        for field in required_fields:
            if field not in node:
                logger.error(f"Node {index}: Missing required field '{field}'")
                return False
        
        # Allow any string type (no longer restricted to ComponentType enum)
        if not isinstance(node['type'], str) or not node['type'].strip():
            logger.error(f"Node {index}: Component type must be a non-empty string")
            return False
        
        return True
    
    def _validate_relationship(self, rel: Dict[str, Any], index: int) -> bool:
        """Validate individual relationship structure."""
        required_fields = ['source_id', 'target_id', 'type']
        
        for field in required_fields:
            if field not in rel:
                logger.error(f"Relationship {index}: Missing required field '{field}'")
                return False
        
        # Allow any string type (no longer restricted to RelationshipType enum)
        if not isinstance(rel['type'], str) or not rel['type'].strip():
            logger.error(f"Relationship {index}: Relationship type must be a non-empty string")
            return False
        
        return True
    
    def upload_image(self, image_path: str) -> Dict[str, Any]:
        """Upload an image diagram using existing scene graph processing."""
        logger.info(f"Uploading image: {image_path}")
        
        # Validate file exists
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found: {image_path}")
        
        # Validate file extension
        ext = os.path.splitext(image_path)[1].lower()
        if ext not in self.config.ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {ext}")
        
        # Read file
        with open(image_path, 'rb') as f:
            file_bytes = f.read()
        
        # Validate file size
        if len(file_bytes) > self.config.MAX_FILE_SIZE:
            raise ValueError(f"File too large. Maximum size: {self.config.MAX_FILE_SIZE} bytes")
        
        filename = os.path.basename(image_path)
        
        try:
            # Save to blob storage
            file_id, blob_url = blob_storage.save_uploaded_file(
                file_bytes, filename, self.user_id, self.building_id
            )
            logger.info(f"Image uploaded to blob storage: {blob_url}")
            
            # Process with scene graph service
            scene_graph = self.scene_service.create_scene_graph_from_file(filename, file_bytes)
            
            # Upload to K8s application if API URL is provided
            api_result = None
            if self.api_url:
                api_result = self._upload_to_api(file_bytes, filename)
            
            result = {
                'type': 'image',
                'file_id': file_id,
                'blob_url': blob_url,
                'scene_graph_id': scene_graph.diagram_id,
                'title': scene_graph.title,
                'components_count': len(scene_graph.nodes),
                'relationships_count': len(scene_graph.relationships),
                'api_upload': api_result
            }
            
            logger.info(f"Image upload completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Failed to upload image: {e}")
            raise
    
    def upload_json_graph(self, graph_path: str) -> Dict[str, Any]:
        """Upload a JSON-defined Neo4j graph."""
        logger.info(f"Uploading JSON graph: {graph_path}")
        
        # Validate file exists
        if not os.path.exists(graph_path):
            raise FileNotFoundError(f"Graph file not found: {graph_path}")
        
        # Load and validate JSON
        try:
            with open(graph_path, 'r') as f:
                graph_data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {e}")
        
        # Validate graph structure
        if not self.validate_json_graph(graph_data):
            raise ValueError("JSON graph validation failed")
        
        try:
            # Convert to SceneGraph model
            scene_graph = self._json_to_scene_graph(graph_data)
            
            # Store in Neo4j
            success = db.store_scene_graph(scene_graph)
            if not success:
                raise Exception("Failed to store scene graph in Neo4j")
            
            # Create Drawing record in PostgreSQL
            self._create_drawing_record(scene_graph)
            
            logger.info(f"JSON graph uploaded to Neo4j and SQL database successfully")
            
            result = {
                'type': 'json_graph',
                'scene_graph_id': scene_graph.diagram_id,
                'title': scene_graph.title,
                'components_count': len(scene_graph.nodes),
                'relationships_count': len(scene_graph.relationships)
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to upload JSON graph: {e}")
            raise
    
    def _json_to_scene_graph(self, graph_data: Dict[str, Any]) -> SceneGraph:
        """Convert JSON graph data to SceneGraph model."""
        # Convert nodes
        nodes = []
        for node_data in graph_data['nodes']:
            # Create a mock node object if core modules aren't available
            if HAS_CORE_MODULES:
                node = SceneGraphNode(
                    id=node_data['id'],
                    type=node_data['type'],  # Use string directly, not enum
                    name=node_data['name'],
                    properties=node_data.get('properties', {}),
                    position=node_data.get('position'),
                    dimensions=node_data.get('dimensions')
                )
            else:
                # Create a dict representation when modules aren't available
                node = {
                    'id': node_data['id'],
                    'type': node_data['type'],
                    'name': node_data['name'],
                    'properties': node_data.get('properties', {}),
                    'position': node_data.get('position'),
                    'dimensions': node_data.get('dimensions')
                }
            nodes.append(node)
        
        # Convert relationships
        relationships = []
        for rel_data in graph_data['relationships']:
            if HAS_CORE_MODULES:
                rel = SceneGraphRelationship(
                    source_id=rel_data['source_id'],
                    target_id=rel_data['target_id'],
                    type=rel_data['type'],  # Use string directly, not enum
                    properties=rel_data.get('properties')
                )
            else:
                # Create a dict representation when modules aren't available
                rel = {
                    'source_id': rel_data['source_id'],
                    'target_id': rel_data['target_id'],
                    'type': rel_data['type'],
                    'properties': rel_data.get('properties', {})
                }
            relationships.append(rel)
        
        # Create scene graph
        scene_graph = SceneGraph(
            diagram_id=graph_data.get('diagram_id', str(uuid.uuid4())),
            title=graph_data['title'],
            nodes=nodes,
            relationships=relationships,
            metadata=graph_data.get('metadata', {
                'source_type': 'json_upload',
                'user_id': self.user_id,
                'building_id': self.building_id,
                'upload_timestamp': datetime.now().isoformat()
            })
        )
        
        return scene_graph
    
    def _create_drawing_record(self, scene_graph) -> None:
        """Create a Drawing record in PostgreSQL."""
        try:
            from auth_database import auth_db
            from auth_models import Drawing
            
            # Get database session
            db_session = next(auth_db.get_session())
            
            try:
                # Create drawing record
                drawing = Drawing(
                    filename=f"{scene_graph.title or 'Uploaded Graph'}.json",
                    title=scene_graph.title or "Uploaded Graph",
                    building_id=self.building_id,
                    scene_graph_id=scene_graph.diagram_id,
                    uploaded_by=self.user_id,
                    file_path=None  # No file path for JSON-only uploads
                )
                
                db_session.add(drawing)
                db_session.commit()
                db_session.refresh(drawing)
                
                logger.info(f"Created drawing record: {drawing.id} for scene graph {scene_graph.diagram_id}")
                
            finally:
                db_session.close()
                
        except Exception as e:
            logger.warning(f"Failed to create drawing record: {e}")
            # Don't fail the whole upload if SQL fails
            pass
    
    def _upload_to_api(self, file_bytes: bytes, filename: str) -> Dict[str, Any]:
        """Upload to K8s application via API."""
        if not HAS_REQUESTS:
            logger.warning("requests module not available, skipping API upload")
            return {'error': 'requests module not available'}
        
        try:
            # Note: This would require authentication token in a real scenario
            # For now, we'll attempt without auth for local testing
            files = {'file': (filename, file_bytes)}
            data = {'building_id': self.building_id}
            
            response = requests.post(
                f"{self.api_url}/upload",
                files=files,
                data=data,
                timeout=30
            )
            
            if response.status_code == 200:
                logger.info("Successfully uploaded to API")
                return response.json()
            else:
                logger.warning(f"API upload failed: {response.status_code} - {response.text}")
                return {'error': f"API upload failed: {response.status_code}"}
                
        except Exception as e:
            logger.warning(f"Failed to upload to API: {e}")
            return {'error': str(e)}
    
    def upload_both(self, image_path: str, graph_path: str) -> Dict[str, Any]:
        """Upload both image and JSON graph."""
        logger.info("Uploading both image and JSON graph")
        
        try:
            # Upload the JSON graph first (no AI processing)
            graph_result = self.upload_json_graph(graph_path)
            
            # Upload image to blob storage only (skip AI processing since we have the graph)
            image_result = self.upload_image_only(image_path)
            
            result = {
                'type': 'combined',
                'image_upload': image_result,
                'graph_upload': graph_result
            }
            
            logger.info("Combined upload completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Failed to upload both files: {e}")
            raise

    def upload_image_only(self, image_path: str) -> Dict[str, Any]:
        """Upload image to blob storage without AI processing."""
        logger.info(f"Uploading image to storage: {image_path}")
        
        # Validate file exists
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found: {image_path}")
        
        # Validate file extension
        ext = os.path.splitext(image_path)[1].lower()
        if ext not in self.config.ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {ext}")
        
        # Read file
        with open(image_path, 'rb') as f:
            file_bytes = f.read()
        
        # Validate file size
        if len(file_bytes) > self.config.MAX_FILE_SIZE:
            raise ValueError(f"File too large. Maximum size: {self.config.MAX_FILE_SIZE} bytes")
        
        filename = os.path.basename(image_path)
        
        try:
            # Save to blob storage only
            file_id, blob_url = blob_storage.save_uploaded_file(
                file_bytes, filename, self.user_id, self.building_id
            )
            logger.info(f"Image uploaded to blob storage: {blob_url}")
            
            result = {
                'type': 'image_only',
                'file_id': file_id,
                'blob_url': blob_url,
                'filename': filename
            }
            
            logger.info(f"Image-only upload completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Failed to upload image: {e}")
            raise


def create_sample_graph_json(output_path: str = "sample_graph.json"):
    """Create a sample JSON graph file for testing."""
    sample_graph = {
        "diagram_id": str(uuid.uuid4()),
        "title": "Sample Building System",
        "nodes": [
            {
                "id": "pipe_001",
                "type": "pipe",
                "name": "Main Water Supply",
                "properties": {
                    "material": "copper",
                    "diameter": "2 inch",
                    "length": "10 feet"
                },
                "position": {"x": 100, "y": 200},
                "dimensions": {"width": 200, "height": 20}
            },
            {
                "id": "valve_001",
                "type": "valve",
                "name": "Main Shutoff Valve",
                "properties": {
                    "material": "brass",
                    "type": "ball_valve"
                },
                "position": {"x": 50, "y": 200},
                "dimensions": {"width": 30, "height": 30}
            },
            {
                "id": "fixture_001",
                "type": "fixture",
                "name": "Kitchen Sink",
                "properties": {
                    "type": "sink",
                    "material": "stainless_steel"
                },
                "position": {"x": 320, "y": 180},
                "dimensions": {"width": 60, "height": 40}
            }
        ],
        "relationships": [
            {
                "source_id": "valve_001",
                "target_id": "pipe_001",
                "type": "CONNECTS_TO",
                "properties": {
                    "connection_type": "threaded",
                    "flow_direction": "downstream"
                }
            },
            {
                "source_id": "pipe_001",
                "target_id": "fixture_001",
                "type": "FLOWS_TO",
                "properties": {
                    "flow_rate": "5 GPM"
                }
            }
        ],
        "metadata": {
            "diagram_type": "plumbing",
            "scale": "1:100",
            "building_zone": "kitchen",
            "floor_level": "ground"
        }
    }
    
    with open(output_path, 'w') as f:
        json.dump(sample_graph, f, indent=2)
    
    print(f"Sample graph JSON created: {output_path}")
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description="Upload diagrams (images and Neo4j graphs) to the building intelligence system"
    )
    
    parser.add_argument("--user-id", type=int, required=True,
                       help="User ID for the upload")
    parser.add_argument("--building-id", type=int, required=True,
                       help="Building ID for the upload")
    parser.add_argument("--image", type=str,
                       help="Path to image diagram file")
    parser.add_argument("--graph", type=str,
                       help="Path to JSON graph file")
    parser.add_argument("--api-url", type=str, default="http://localhost:8000",
                       help="API URL for K8s application (default: http://localhost:8000)")
    parser.add_argument("--create-sample", action="store_true",
                       help="Create a sample JSON graph file")
    parser.add_argument("--sample-output", type=str, default="sample_graph.json",
                       help="Output path for sample JSON graph")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="Enable verbose logging")
    
    args = parser.parse_args()
    
    # Configure logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Create sample graph if requested
    if args.create_sample:
        create_sample_graph_json(args.sample_output)
        return
    
    # Validate arguments
    if not args.image and not args.graph:
        parser.error("Must provide either --image or --graph (or both)")
    
    try:
        # Initialize uploader
        uploader = DiagramUploader(args.user_id, args.building_id, args.api_url)
        
        # Perform upload based on arguments
        if args.image and args.graph:
            result = uploader.upload_both(args.image, args.graph)
        elif args.image:
            result = uploader.upload_image(args.image)
        elif args.graph:
            result = uploader.upload_json_graph(args.graph)
        
        # Print results
        print("\n" + "="*60)
        print("UPLOAD RESULTS")
        print("="*60)
        print(json.dumps(result, indent=2))
        print("="*60)
        print("Upload completed successfully!")
        
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()