import os
import base64
import json
import logging
import requests
from typing import Dict, Any, Optional
from ..models import SubmissionRequest, GraphExport

logger = logging.getLogger(__name__)

class SubmissionService:
    def __init__(self):
        self.main_app_url = os.getenv("MAIN_APP_URL", "http://localhost:8000")
        
    def submit_graph(self, submission: SubmissionRequest) -> Dict[str, Any]:
        """Submit the graph data to both Neo4j and the main application."""
        try:
            results = {
                "neo4j_result": None,
                "app_result": None,
                "success": False,
                "errors": []
            }
            
            # Export graph to Neo4j format
            from .graph_service import graph_service
            graph_export = graph_service.export_graph(submission.graph_data.diagram_id)
            
            if not graph_export:
                results["errors"].append("Failed to export graph data")
                return results
            
            # Submit to main application if image is provided
            if submission.image_base64 and submission.image_filename:
                app_result = self._submit_to_main_app(submission, graph_export)
                results["app_result"] = app_result
                
                if not app_result.get("success"):
                    results["errors"].append(f"Main app submission failed: {app_result.get('error', 'Unknown error')}")
            
            # Submit to Neo4j via the upload script
            neo4j_result = self._submit_to_neo4j(graph_export, submission.user_id, submission.building_id)
            results["neo4j_result"] = neo4j_result
            
            if not neo4j_result.get("success"):
                results["errors"].append(f"Neo4j submission failed: {neo4j_result.get('error', 'Unknown error')}")
            
            # Mark as successful if at least one submission succeeded
            results["success"] = (
                (results["app_result"] and results["app_result"].get("success")) or
                (results["neo4j_result"] and results["neo4j_result"].get("success"))
            )
            
            return results
            
        except Exception as e:
            logger.error(f"Submission failed: {e}")
            return {
                "success": False,
                "errors": [f"Submission service error: {str(e)}"],
                "neo4j_result": None,
                "app_result": None
            }
    
    def _submit_to_main_app(self, submission: SubmissionRequest, graph_export: GraphExport) -> Dict[str, Any]:
        """Submit image and metadata to the main application."""
        try:
            # Decode base64 image
            image_data = base64.b64decode(submission.image_base64)
            
            # Prepare files and data
            files = {
                'file': (submission.image_filename, image_data, 'image/png')
            }
            
            data = {
                'building_id': submission.building_id,
                # Note: In a real implementation, you'd need to handle authentication
                # This might require getting a JWT token for the user
            }
            
            # Submit to main application upload endpoint
            response = requests.post(
                f"{self.main_app_url}/upload",
                files=files,
                data=data,
                timeout=30
            )
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "data": response.json()
                }
            else:
                return {
                    "success": False,
                    "error": f"HTTP {response.status_code}: {response.text}"
                }
                
        except requests.RequestException as e:
            return {
                "success": False,
                "error": f"Request failed: {str(e)}"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Unexpected error: {str(e)}"
            }
    
    def _submit_to_neo4j(self, graph_export: GraphExport, user_id: int, building_id: int) -> Dict[str, Any]:
        """Submit graph data to Neo4j using the diagram upload script."""
        try:
            # Create a temporary JSON file with the graph data
            import tempfile
            import subprocess
            import sys
            
            graph_json = {
                "diagram_id": graph_export.diagram_id,
                "title": graph_export.title,
                "nodes": graph_export.nodes,
                "relationships": graph_export.relationships,
                "metadata": graph_export.metadata
            }
            
            # Write to temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as temp_file:
                json.dump(graph_json, temp_file, indent=2)
                temp_file_path = temp_file.name
            
            try:
                # Call the diagram upload script
                # Note: This assumes the script is in the parent directory
                script_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                         "..", "diagram_upload.py")
                
                result = subprocess.run([
                    sys.executable, script_path,
                    "--user-id", str(user_id),
                    "--building-id", str(building_id),
                    "--graph", temp_file_path
                ], capture_output=True, text=True, timeout=60)
                
                if result.returncode == 0:
                    return {
                        "success": True,
                        "output": result.stdout
                    }
                else:
                    return {
                        "success": False,
                        "error": f"Upload script failed: {result.stderr}"
                    }
                    
            finally:
                # Clean up temporary file
                try:
                    os.unlink(temp_file_path)
                except OSError:
                    pass
                    
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "Upload script timed out"
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Neo4j submission failed: {str(e)}"
            }
    
    def get_users_and_buildings(self) -> Dict[str, Any]:
        """Get list of users and buildings from the main application."""
        try:
            # Note: This would typically require authentication
            # For now, return mock data or try to fetch without auth
            
            # Try to get users (this endpoint might not exist)
            try:
                users_response = requests.get(f"{self.main_app_url}/auth/users", timeout=10)
                users = users_response.json() if users_response.status_code == 200 else []
            except:
                users = [
                    {"id": 1, "username": "admin", "email": "admin@example.com"},
                    {"id": 2, "username": "user1", "email": "user1@example.com"}
                ]
            
            # Try to get buildings (this endpoint might not exist)
            try:
                buildings_response = requests.get(f"{self.main_app_url}/buildings", timeout=10)
                buildings = buildings_response.json() if buildings_response.status_code == 200 else []
            except:
                buildings = [
                    {"id": 1, "name": "Main Building", "address": "123 Main St"},
                    {"id": 2, "name": "Secondary Building", "address": "456 Oak Ave"}
                ]
            
            return {
                "users": users,
                "buildings": buildings
            }
            
        except Exception as e:
            logger.warning(f"Failed to fetch users/buildings: {e}")
            # Return mock data as fallback
            return {
                "users": [
                    {"id": 1, "username": "admin", "email": "admin@example.com"},
                    {"id": 2, "username": "user1", "email": "user1@example.com"}
                ],
                "buildings": [
                    {"id": 1, "name": "Main Building", "address": "123 Main St"},
                    {"id": 2, "name": "Secondary Building", "address": "456 Oak Ave"}
                ]
            }

# Global service instance
submission_service = SubmissionService()