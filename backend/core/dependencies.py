import hmac
import logging

from fastapi import Header, HTTPException, Request, status
from supabase_auth.errors import AuthApiError

from core.config import settings

logger = logging.getLogger(__name__)


async def get_current_user(request: Request) -> dict:
    """Verify the Supabase JWT from the Authorization header and return the user."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    token = auth_header.removeprefix("Bearer ").strip()
    supabase = request.app.state.supabase
    try:
        response = supabase.auth.get_user(token)
    except AuthApiError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    if not response or not response.user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    return {"id": response.user.id, "email": response.user.email}


def require_admin_key(
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> None:
    """Require a matching X-Admin-Key header for admin/sync endpoints.

    Fails closed when ADMIN_API_KEY is unset in production. Comparison is
    constant-time so a mismatch cannot be timed.
    """
    expected = settings.admin_api_key
    if not expected:
        # Fail closed: an unset key must never leave admin routes open,
        # especially in production.
        logger.error(
            "ADMIN_API_KEY is unset (environment=%s); rejecting admin request",
            settings.environment,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin API is not configured",
        )

    if not x_admin_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Admin-Key header",
        )

    if not hmac.compare_digest(x_admin_key, expected):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin key",
        )
