from typing import Any, Dict, List, Optional

import httpx

from backend.core.config import settings
from backend.core.logging import logger
from backend.core.security import AuthenticatedUser


class SupabaseRLSError(RuntimeError):
    """Raised when a Supabase REST call fails."""


class SupabaseRepository:
    """Thin PostgREST client enforcing Row Level Security via the caller's JWT."""

    def _headers(self, user: AuthenticatedUser, prefer: str = "return=representation") -> Dict[str, str]:
        return {
            "apikey": settings.supabase_anon_key,
            "Authorization": f"Bearer {user.access_token}",
            "Content-Type": "application/json",
            "Prefer": prefer,
        }

    def _rest_url(self, table: str) -> str:
        return f"{settings.supabase_url.rstrip('/')}/rest/v1/{table}"

    async def ensure_user_profile(self, user: AuthenticatedUser) -> None:
        if not settings.supabase_configured:
            return
        payload = {
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                self._rest_url("users"),
                headers=self._headers(user, prefer="resolution=ignore-duplicates,return=minimal"),
                json=payload,
            )
        if resp.status_code not in (200, 201, 204, 409):
            logger.warning("ensure_user_profile returned status %s: %s", resp.status_code, resp.text)

    async def save_analysis_with_signals(
        self,
        user: AuthenticatedUser,
        *,
        cycle_type: str,
        module_name: str,
        input_type: str,
        analysis_status: str,
        risk_score: Optional[int],
        explanation: str,
        raw_metadata: Dict[str, Any],
        signals: List[Dict[str, Any]],
        incident_id: Optional[str] = None,
    ) -> Optional[str]:
        if not settings.supabase_configured:
            return None

        await self.ensure_user_profile(user)
        analysis_row = {
            "user_id": user.id,
            "incident_id": incident_id,
            "cycle_type": cycle_type,
            "module_name": module_name,
            "input_type": input_type,
            "analysis_status": analysis_status,
            "risk_score": risk_score,
            "explanation": explanation,
            "raw_metadata": raw_metadata,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                self._rest_url("analyses"),
                headers=self._headers(user),
                json=analysis_row,
            )
            if resp.status_code not in (200, 201):
                raise SupabaseRLSError(f"Failed to insert analysis: {resp.status_code} {resp.text}")
            inserted = resp.json()
            analysis_id = inserted[0]["id"] if inserted else None

            if analysis_id and signals:
                signal_rows = [
                    {
                        "analysis_id": analysis_id,
                        "signal_name": s["signal_name"],
                        "evidence": s.get("evidence", ""),
                        "score": s.get("score"),
                        "confidence": str(s.get("confidence", "unknown")),
                        "quality_status": s.get("quality_status", "sufficient"),
                    }
                    for s in signals
                ]
                sig_resp = await client.post(
                    self._rest_url("analysis_signals"),
                    headers=self._headers(user, prefer="return=minimal"),
                    json=signal_rows,
                )
                if sig_resp.status_code not in (200, 201, 204):
                    logger.warning("Failed to insert analysis_signals: %s", sig_resp.text)

        return analysis_id

    async def list_analyses(self, user: AuthenticatedUser, limit: int = 50) -> List[Dict[str, Any]]:
        if not settings.supabase_configured:
            return []
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                self._rest_url("analyses"),
                headers=self._headers(user, prefer="return=representation"),
                params={"select": "*,analysis_signals(*)", "order": "created_at.desc", "limit": str(limit)},
            )
            if resp.status_code != 200:
                raise SupabaseRLSError(f"Failed to list analyses: {resp.status_code} {resp.text}")
            return resp.json()

    async def list_incidents(self, user: AuthenticatedUser, limit: int = 50) -> List[Dict[str, Any]]:
        if not settings.supabase_configured:
            return []
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                self._rest_url("incidents"),
                headers=self._headers(user, prefer="return=representation"),
                params={"select": "*", "order": "created_at.desc", "limit": str(limit)},
            )
            if resp.status_code != 200:
                raise SupabaseRLSError(f"Failed to list incidents: {resp.status_code} {resp.text}")
            return resp.json()

    async def delete_analysis(self, user: AuthenticatedUser, analysis_id: str) -> bool:
        if not settings.supabase_configured:
            return False
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(
                self._rest_url("analyses"),
                headers=self._headers(user, prefer="return=representation"),
                params={"id": f"eq.{analysis_id}"},
            )
            if resp.status_code not in (200, 204):
                raise SupabaseRLSError(f"Failed to delete analysis: {resp.status_code} {resp.text}")
            return True

    async def create_incident(self, user: AuthenticatedUser, title: str) -> Dict[str, Any]:
        if not settings.supabase_configured:
            raise SupabaseRLSError("Supabase is not configured.")
        await self.ensure_user_profile(user)
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                self._rest_url("incidents"),
                headers=self._headers(user),
                json={"user_id": user.id, "title": title, "status": "open"},
            )
            if resp.status_code not in (200, 201):
                raise SupabaseRLSError(f"Failed to create incident: {resp.status_code} {resp.text}")
            return resp.json()[0]

    async def get_incident_with_analyses(
        self, user: AuthenticatedUser, incident_id: str
    ) -> Optional[Dict[str, Any]]:
        if not settings.supabase_configured:
            return None
        async with httpx.AsyncClient(timeout=10.0) as client:
            inc_resp = await client.get(
                self._rest_url("incidents"),
                headers=self._headers(user),
                params={"id": f"eq.{incident_id}", "select": "*"},
            )
            if inc_resp.status_code != 200 or not inc_resp.json():
                return None
            incident = inc_resp.json()[0]

            ana_resp = await client.get(
                self._rest_url("analyses"),
                headers=self._headers(user),
                params={
                    "incident_id": f"eq.{incident_id}",
                    "select": "*,analysis_signals(*)",
                    "order": "created_at.asc",
                },
            )
            analyses = ana_resp.json() if ana_resp.status_code == 200 else []
            incident["analyses"] = analyses
            return incident

    async def attach_analysis_to_incident(
        self, user: AuthenticatedUser, incident_id: str, analysis_id: str
    ) -> bool:
        if not settings.supabase_configured:
            return False
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.patch(
                self._rest_url("analyses"),
                headers=self._headers(user),
                params={"id": f"eq.{analysis_id}"},
                json={"incident_id": incident_id},
            )
            if resp.status_code not in (200, 204):
                raise SupabaseRLSError(f"Failed to attach analysis: {resp.status_code} {resp.text}")
            return bool(resp.json()) if resp.text else True

    async def update_incident_scores(
        self,
        user: AuthenticatedUser,
        incident_id: str,
        *,
        hook_risk: Optional[int],
        approach_risk: Optional[int],
        overall_risk: Optional[int],
    ) -> None:
        if not settings.supabase_configured:
            return
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.patch(
                self._rest_url("incidents"),
                headers=self._headers(user, prefer="return=minimal"),
                params={"id": f"eq.{incident_id}"},
                json={
                    "hook_risk": hook_risk,
                    "approach_risk": approach_risk,
                    "overall_risk": overall_risk,
                },
            )

    async def delete_incident(self, user: AuthenticatedUser, incident_id: str) -> bool:
        if not settings.supabase_configured:
            return False
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(
                self._rest_url("incidents"),
                headers=self._headers(user, prefer="return=minimal"),
                params={"id": f"eq.{incident_id}"},
            )
            return resp.status_code in (200, 204)

    async def list_trusted_contacts(self, user: AuthenticatedUser) -> List[Dict[str, Any]]:
        if not settings.supabase_configured:
            return []
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                self._rest_url("trusted_contacts"),
                headers=self._headers(user),
                params={"select": "*", "order": "created_at.desc"},
            )
            return resp.json() if resp.status_code == 200 else []

    async def create_trusted_contact(
        self, user: AuthenticatedUser, *, contact_name: str, verification_method: str, consent_status: str = "pending"
    ) -> Dict[str, Any]:
        if not settings.supabase_configured:
            raise SupabaseRLSError("Supabase is not configured.")
        await self.ensure_user_profile(user)
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                self._rest_url("trusted_contacts"),
                headers=self._headers(user),
                json={
                    "user_id": user.id,
                    "contact_name": contact_name,
                    "verification_method": verification_method,
                    "consent_status": consent_status,
                },
            )
            if resp.status_code not in (200, 201):
                raise SupabaseRLSError(f"Failed to create trusted contact: {resp.status_code} {resp.text}")
            return resp.json()[0]

    async def delete_trusted_contact(self, user: AuthenticatedUser, contact_id: str) -> bool:
        if not settings.supabase_configured:
            return False
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.delete(
                self._rest_url("trusted_contacts"),
                headers=self._headers(user, prefer="return=minimal"),
                params={"id": f"eq.{contact_id}"},
            )
            return resp.status_code in (200, 204)


repo = SupabaseRepository()
