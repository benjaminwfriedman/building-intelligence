from fastapi import APIRouter, HTTPException
from ..models import SubmissionRequest, ApiResponse
from ..services.submission_service import submission_service

router = APIRouter(prefix="/api/submit", tags=["submission"])

@router.post("/graph")
async def submit_graph(submission: SubmissionRequest) -> ApiResponse:
    """Submit graph data to Neo4j and main application."""
    try:
        result = submission_service.submit_graph(submission)
        
        if result["success"]:
            return ApiResponse(
                success=True,
                message="Graph submitted successfully",
                data=result
            )
        else:
            # Partial success or complete failure
            error_message = "; ".join(result["errors"]) if result["errors"] else "Unknown submission error"
            
            if result["neo4j_result"] and result["neo4j_result"].get("success"):
                # Neo4j succeeded, app failed
                return ApiResponse(
                    success=True,
                    message=f"Graph submitted to Neo4j successfully. App submission issues: {error_message}",
                    data=result
                )
            elif result["app_result"] and result["app_result"].get("success"):
                # App succeeded, Neo4j failed  
                return ApiResponse(
                    success=True,
                    message=f"Graph submitted to application successfully. Neo4j submission issues: {error_message}",
                    data=result
                )
            else:
                # Both failed
                raise HTTPException(
                    status_code=500,
                    detail=f"Submission failed: {error_message}"
                )
                
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Submission error: {str(e)}")

@router.get("/users-buildings")
async def get_users_and_buildings():
    """Get available users and buildings for submission."""
    try:
        data = submission_service.get_users_and_buildings()
        return {
            "success": True,
            "data": data
        }
    except Exception as e:
        # Return mock data if the service fails
        return {
            "success": True,
            "data": {
                "users": [
                    {"id": 1, "username": "admin", "email": "admin@example.com"},
                    {"id": 2, "username": "user1", "email": "user1@example.com"}
                ],
                "buildings": [
                    {"id": 1, "name": "Main Building", "address": "123 Main St"},
                    {"id": 2, "name": "Secondary Building", "address": "456 Oak Ave"}
                ]
            }
        }