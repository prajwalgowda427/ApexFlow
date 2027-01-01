"""Project membership checks for ticket-service.

ticket-service owns tickets/comments/attachments but not projects or project
memberships. Every route therefore asks project-service (with the caller's own
bearer token, so project-service enforces the membership rule) whether the
caller may access the owning project. Results are intentionally not cached so
revoking a membership takes effect immediately.
"""

import os

import httpx
from fastapi import Header, HTTPException, status

PROJECT_SERVICE_URL = os.getenv("PROJECT_SERVICE_URL", "http://project-service:8003").rstrip("/")
_TIMEOUT = httpx.Timeout(float(os.getenv("PROJECT_ACCESS_TIMEOUT", "5")))


class ProjectAccess:
    def __init__(self, authorization: str):
        self.authorization = authorization

    def _headers(self) -> dict:
        return {"Authorization": self.authorization} if self.authorization else {}

    def ensure_member(self, project_id: int) -> None:
        """Raise 401/403/404 if the caller cannot access ``project_id``."""
        if not self.authorization:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            response = httpx.get(
                f"{PROJECT_SERVICE_URL}/projects/{project_id}",
                headers=self._headers(),
                timeout=_TIMEOUT,
            )
        except httpx.HTTPError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Project service unavailable",
            )
        if response.status_code in (401, 403):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not a member of this project",
            )
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Project not found")
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Project service error",
            )

    def member_project_ids(self):
        """Return the caller's accessible project ids (or None for unrestricted)."""
        if not self.authorization:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        try:
            response = httpx.get(
                f"{PROJECT_SERVICE_URL}/projects/memberships/me",
                headers=self._headers(),
                timeout=_TIMEOUT,
            )
        except httpx.HTTPError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Project service unavailable",
            )
        if response.status_code == 200:
            try:
                return {int(item) for item in response.json()}
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Project service error",
                )
        if response.status_code in (401, 403):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Project service error",
        )


def get_project_access(authorization: str = Header(default="")) -> ProjectAccess:
    return ProjectAccess(authorization)


# Time Complexity: O(1) + one HTTP membership check
# Space Complexity: O(1)
