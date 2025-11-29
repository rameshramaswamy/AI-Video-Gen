from fastapi import Header, HTTPException, Depends
from typing import List, Optional

class UserRole:
    ADMIN = "admin"
    CREATOR = "creator"
    VIEWER = "viewer"

async def get_current_user_role(x_user_role: Optional[str] = Header(default="viewer")):
    """
    Simulates extracting role from a JWT or API Gateway Header.
    In production, this would decode a Bearer Token.
    """
    return x_user_role

class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, role: str = Depends(get_current_user_role)):
        if role not in self.allowed_roles:
            raise HTTPException(
                status_code=403, 
                detail=f"Operation not permitted for role: {role}"
            )
        return True