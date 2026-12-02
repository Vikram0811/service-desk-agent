"""
Minimal sign-in for the approval UI.

If APP_USER and APP_PASSWORD are set (they will be in the cloud), every page and API call needs
HTTP Basic credentials, and the signed-in username is recorded as the approver in the audit trail.
If they are not set (local development), requests are allowed and the approver is "human.lead".

This is deliberately simple. A production system would use the company's single sign-on
(for example Microsoft Entra ID on Azure) so approvers are real, individually named people.
"""
import os
import secrets

from fastapi import Depends, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials

_basic = HTTPBasic(auto_error=False)
DEV_APPROVER = "human.lead"


def current_user(credentials: HTTPBasicCredentials | None = Depends(_basic)) -> str:
    expected_user = os.environ.get("APP_USER")
    expected_password = os.environ.get("APP_PASSWORD")
    if not expected_user or not expected_password:
        return DEV_APPROVER

    ok = credentials is not None and (
        secrets.compare_digest(credentials.username.encode(), expected_user.encode())
        and secrets.compare_digest(credentials.password.encode(), expected_password.encode())
    )
    if not ok:
        raise HTTPException(status_code=401, detail="Sign in required",
                            headers={"WWW-Authenticate": 'Basic realm="service-desk"'})
    return credentials.username
