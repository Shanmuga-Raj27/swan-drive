"""
backend/tests/unit/services/test_otp_delivery.py

Unit tests for local dev OTP generation and Resend email bypass modes.
"""
import asyncio
import logging
from unittest.mock import patch

import pytest

from app.core import security
from app.services.email.resend_service import ResendDeliveryError, send_otp_email


def test_generate_otp_uses_fixed_code_only_in_dev_fixed_mode():
    with patch.object(security.settings, "APP_ENV", "development"), \
         patch.object(security.settings, "OTP_DELIVERY_MODE", "dev_fixed"), \
         patch.object(security.settings, "DEV_FIXED_OTP", "654321"):
        assert security.generate_otp() == "654321"

    with patch.object(security.settings, "APP_ENV", "production"), \
         patch.object(security.settings, "OTP_DELIVERY_MODE", "dev_fixed"), \
         patch.object(security.settings, "DEV_FIXED_OTP", "654321"):
        otp = security.generate_otp()
        assert len(otp) == 6
        assert otp.isdigit()


def test_send_otp_email_console_logs_and_skips_resend(caplog):
    async def _run():
        with patch("app.services.email.resend_service.settings.APP_ENV", "development"), \
             patch("app.services.email.resend_service.settings.OTP_DELIVERY_MODE", "console"), \
             patch("app.services.email.resend_service.httpx.AsyncClient") as mock_http:
            with caplog.at_level(logging.WARNING):
                res = await send_otp_email("dev@example.com", "246810")
            assert res == {"id": "dev-console"}
            mock_http.assert_not_called()
            assert "[DEV OTP] mode=console email=dev@example.com otp=246810" in caplog.text

    asyncio.run(_run())


def test_send_otp_email_blocks_dev_mode_in_production():
    async def _run():
        with patch("app.services.email.resend_service.settings.APP_ENV", "production"), \
             patch("app.services.email.resend_service.settings.OTP_DELIVERY_MODE", "console"):
            with pytest.raises(ResendDeliveryError, match="forbidden in production"):
                await send_otp_email("prod@example.com", "123456")

    asyncio.run(_run())
