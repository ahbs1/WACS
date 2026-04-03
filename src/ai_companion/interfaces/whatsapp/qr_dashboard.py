import io
import logging
from typing import Optional

import qrcode
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response, JSONResponse

from ai_companion.interfaces.whatsapp.instance_manager import get_instance_manager

logger = logging.getLogger(__name__)

dashboard_router = APIRouter()


DASHBOARD_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>WACS - Dashboard</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }

        body {
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background: #0a0a0f;
            color: #e0e0e5;
            min-height: 100vh;
            padding: 24px;
        }

        .header {
            text-align: center;
            margin-bottom: 32px;
        }

        .header h1 {
            font-size: 32px;
            font-weight: 700;
            background: linear-gradient(135deg, #25D366, #128C7E);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }

        .header p { color: #888; font-size: 14px; margin-top: 4px; }

        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
            gap: 20px;
            max-width: 1200px;
            margin: 0 auto;
        }

        .card {
            background: linear-gradient(145deg, #14141f, #1a1a2e);
            border: 1px solid rgba(255, 255, 255, 0.06);
            border-radius: 16px;
            padding: 24px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
        }

        .card-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            margin-bottom: 16px;
        }

        .card-header h3 { font-size: 18px; color: #fff; }

        .status-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            padding: 4px 12px;
            border-radius: 100px;
            font-size: 12px;
            font-weight: 600;
        }

        .status-dot {
            width: 8px; height: 8px;
            border-radius: 50%;
            animation: pulse 2s infinite;
        }

        @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }

        .status-connected { background: rgba(37, 211, 102, 0.1); color: #25D366; border: 1px solid rgba(37, 211, 102, 0.2); }
        .status-connected .status-dot { background: #25D366; }
        .status-waiting { background: rgba(255, 193, 7, 0.1); color: #FFC107; border: 1px solid rgba(255, 193, 7, 0.2); }
        .status-waiting .status-dot { background: #FFC107; }
        .status-disconnected { background: rgba(220, 53, 69, 0.1); color: #DC3545; border: 1px solid rgba(220, 53, 69, 0.2); }
        .status-disconnected .status-dot { background: #DC3545; }

        .qr-wrapper {
            background: #fff;
            border-radius: 12px;
            padding: 12px;
            display: inline-block;
            margin: 12px auto;
            box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
        }

        .qr-wrapper img { width: 200px; height: 200px; display: block; }

        .qr-section { text-align: center; }

        .connected-msg {
            text-align: center; padding: 24px 0; color: #25D366;
        }

        .connected-msg .icon { font-size: 36px; margin-bottom: 8px; }
        .connected-msg p { color: #888; font-size: 13px; }

        .instructions {
            margin-top: 12px;
            padding: 12px;
            background: rgba(255, 255, 255, 0.03);
            border-radius: 10px;
            border: 1px solid rgba(255, 255, 255, 0.05);
            font-size: 12px;
            color: #999;
            line-height: 1.5;
        }

        .bot-id { font-size: 11px; color: #555; margin-top: 8px; }

        .empty-state {
            text-align: center;
            padding: 60px 20px;
            color: #666;
        }

        .empty-state h3 { color: #888; margin-bottom: 12px; }

        .empty-state pre {
            background: rgba(255,255,255,0.03);
            padding: 16px;
            border-radius: 8px;
            font-size: 12px;
            color: #aaa;
            text-align: left;
            display: inline-block;
        }

        .footer {
            text-align: center;
            margin-top: 32px;
            font-size: 12px;
            color: #333;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>📱 WACS Dashboard</h1>
        <p>WhatsApp Agent Customer Service</p>
    </div>

    <div class="grid" id="bot-grid">
        <div class="empty-state">
            <div style="font-size: 48px; margin-bottom: 16px;">⏳</div>
            <h3>Loading...</h3>
        </div>
    </div>

    <div class="footer">
        <p>WACS &mdash; WhatsApp Agent Customer Service</p>
    </div>

    <script>
        let lastData = null;

        async function updateDashboard() {
            try {
                const res = await fetch('/api/bots/status');
                const bots = await res.json();

                if (JSON.stringify(bots) === JSON.stringify(lastData)) return;
                lastData = bots;

                const grid = document.getElementById('bot-grid');

                if (!bots.length) {
                    grid.innerHTML = `
                        <div class="empty-state" style="grid-column: 1/-1;">
                            <div style="font-size: 48px; margin-bottom: 16px;">📭</div>
                            <h3>Belum ada bot yang dikonfigurasi</h3>
                            <p style="margin-bottom: 16px; color: #888;">
                                Buat file konfigurasi JSON di folder <code>data/bots/</code>
                            </p>
                            <pre>{
  "bot_id": "my_bot",
  "name": "My Bot",
  "llm_provider": "gemini",
  "llm_model": "gemini-2.0-flash",
  "llm_api_key_env": "GEMINI_API_KEY",
  "system_prompt": "Kamu adalah asisten yang ramah."
}</pre>
                        </div>`;
                    return;
                }

                grid.innerHTML = bots.map(bot => {
                    const statusClass = bot.status === 'connected' ? 'status-connected'
                        : bot.status === 'waiting_qr' ? 'status-waiting'
                        : 'status-disconnected';

                    const statusText = bot.status === 'connected' ? 'Connected'
                        : bot.status === 'waiting_qr' ? 'Waiting QR'
                        : 'Disconnected';

                    let body = '';
                    if (bot.status === 'connected') {
                        body = `
                            <div class="connected-msg">
                                <div class="icon">✅</div>
                                <h3 style="color:#25D366">Terhubung!</h3>
                                <p>Bot siap menerima pesan.</p>
                            </div>`;
                    } else if (bot.status === 'waiting_qr') {
                        const ts = Date.now();
                        body = `
                            <div class="qr-section">
                                <div class="qr-wrapper">
                                    <img src="/api/bots/${bot.bot_id}/qr?t=${ts}" alt="QR" />
                                </div>
                                <div class="instructions">
                                    <strong>Scan QR:</strong> WhatsApp &gt; Perangkat Tertaut &gt; Tautkan Perangkat
                                </div>
                            </div>`;
                    } else {
                        body = `
                            <div class="connected-msg">
                                <div class="icon">🔴</div>
                                <h3 style="color:#DC3545">Tidak Terhubung</h3>
                                <p>Menunggu QR code...</p>
                            </div>`;
                    }

                    return `
                        <div class="card">
                            <div class="card-header">
                                <h3>${bot.name || bot.bot_id}</h3>
                                <span class="status-badge ${statusClass}">
                                    <span class="status-dot"></span>
                                    ${statusText}
                                </span>
                            </div>
                            ${body}
                            <div class="bot-id">ID: ${bot.bot_id}</div>
                        </div>`;
                }).join('');

            } catch (e) {
                console.error('Dashboard update failed:', e);
            }
        }

        updateDashboard();
        setInterval(updateDashboard, 3000);
    </script>
</body>
</html>
"""


@dashboard_router.get("/", response_class=HTMLResponse)
async def dashboard():
    """Serve the multi-bot dashboard."""
    return HTMLResponse(content=DASHBOARD_HTML)


@dashboard_router.get("/api/bots/status")
async def get_all_statuses():
    """Get status of all bot instances."""
    manager = get_instance_manager()
    return JSONResponse(content=manager.get_all_statuses())


@dashboard_router.get("/api/bots/{bot_id}/qr")
async def get_bot_qr(bot_id: str):
    """Generate QR code image for a specific bot."""
    manager = get_instance_manager()
    client = manager.get_instance(bot_id)

    if not client or not client.qr_code:
        return Response(content="No QR code available", status_code=404)

    try:
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=8,
            border=2,
        )
        qr.add_data(client.qr_code)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        img_buffer = io.BytesIO()
        img.save(img_buffer, format="PNG")
        img_buffer.seek(0)

        return Response(
            content=img_buffer.getvalue(),
            media_type="image/png",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
    except Exception as e:
        logger.error(f"Failed to generate QR for {bot_id}: {e}")
        return Response(content="Failed to generate QR code", status_code=500)


@dashboard_router.get("/api/bots/{bot_id}/status")
async def get_bot_status(bot_id: str):
    """Get status of a specific bot instance."""
    manager = get_instance_manager()
    client = manager.get_instance(bot_id)

    if not client:
        return JSONResponse(content={"error": "Bot not found"}, status_code=404)

    return JSONResponse(content=client.get_status())
