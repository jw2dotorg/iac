from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.request
import os

def send_ntfy(url, title, message, tags, priority=None):
    clean_title = " ".join(str(title).splitlines()).encode("ascii", "ignore").decode("ascii")
    headers = {
        "Title": clean_title,
        "Tags": tags,
    }
    if priority:
        headers["Priority"] = priority
    req = urllib.request.Request(
        url,
        data=message.encode("utf-8"),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        response.read()


def handle_alertmanager(payload):
    alerts = payload.get("alerts", [])
    if not alerts:
        return

    status = payload.get("status", "firing").upper()
    common_labels = payload.get("commonLabels", {})
    alertname = common_labels.get("alertname") or alerts[0].get("labels", {}).get("alertname", "Alert")
    severity = common_labels.get("severity") or alerts[0].get("labels", {}).get("severity", "info")

    if status == "RESOLVED":
        tags = "white_check_mark,green_circle"
        priority = "default"
    elif severity == "critical":
        tags = "rotating_light,red_circle"
        priority = "urgent"
    elif severity == "warning":
        tags = "warning,orange_circle"
        priority = "high"
    else:
        tags = "information_source"
        priority = "default"

    count_suffix = f" x{len(alerts)}" if len(alerts) > 1 else ""
    title = f"[{status}{count_suffix}] {alertname} ({severity})"

    lines = []
    for alert in alerts:
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})
        scope_parts = [
            labels.get("namespace"),
            labels.get("nodename") or labels.get("instance"),
            labels.get("pod"),
        ]
        scope = " / ".join(p for p in scope_parts if p)
        summary = annotations.get("summary") or annotations.get("description") or alertname
        description = annotations.get("description")
        line = f"- {summary}"
        if scope:
            line = f"- [{scope}] {summary}"
        if description and description != summary:
            line += f"\n  {description}"
        lines.append(line)

    url = os.getenv("NTFY_ALERTMANAGER_URL", "http://ntfy.monitoring.svc.cluster.local/alertmanager")
    send_ntfy(url, title, "\n".join(lines), tags, priority=priority)


class WebhookHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)

        try:
            event = json.loads(post_data.decode("utf-8"))

            if self.path.rstrip("/") == "/alertmanager":
                handle_alertmanager(event)
            else:
                # Extract fields for Flux notification events
                kind = event.get("involvedObject", {}).get("kind", "Unknown")
                name = event.get("involvedObject", {}).get("name", "unknown")
                namespace = event.get("involvedObject", {}).get("namespace", "unknown")
                message = event.get("message", "")
                severity = event.get("severity", "info")
                revision = event.get("metadata", {}).get("revision", "")

                # Shorten revision hash if it has @sha1:
                if "sha1:" in revision:
                    revision_hash = revision.split("sha1:")[-1][:7]
                else:
                    revision_hash = revision[:7]

                # Select tags based on severity
                tags = "information_source"
                if severity == "error":
                    tags = "red_circle,warning"
                elif "succeeded" in message.lower() or "finished" in message.lower():
                    tags = "green_circle,white_check_mark"

                # Format message
                msg_text = f"{message}\n\n"
                if revision_hash:
                    msg_text += f"Revision: {revision_hash}"

                title = f"{kind} {namespace}/{name}"
                url = os.getenv("NTFY_GITOPS_URL", "https://ntfy.jw2.org/gitops")
                send_ntfy(url, title, msg_text, tags)
        except Exception as e:
            print(f"Error handling webhook on {self.path}: {e}")

        self.send_response(200)
        self.end_headers()

def run():
    port = int(os.getenv("PORT", 8080))
    server = HTTPServer(('', port), WebhookHandler)
    print(f"Starting ntfy bridge on port {port}...")
    server.serve_forever()

if __name__ == '__main__':
    run()
