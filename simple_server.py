#!/usr/bin/env python3
"""
Simple HTTP server to serve the demo dashboard
"""
import socketserver
import http.server
import webbrowser
import os
from pathlib import Path

class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(Path(__file__).parent), **kwargs)
    
    def do_GET(self):
        if self.path == '/' or self.path == '/dashboard/':
            self.path = '/demo_dashboard.html'
        return super().do_GET()

def serve_demo(port=8080):
    handler = CustomHTTPRequestHandler
    
    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"🌐 Swiss Company Extractor Demo Server")
        print(f"📊 Dashboard URL: http://localhost:{port}/")
        print(f"🔗 Direct link: http://localhost:{port}/demo_dashboard.html")
        print(f"⚡ Server running on port {port}...")
        print(f"📱 Press Ctrl+C to stop")
        
        # Try to open browser automatically
        try:
            webbrowser.open(f"http://localhost:{port}/demo_dashboard.html")
            print(f"🌐 Opening dashboard in default browser...")
        except:
            print(f"💡 Manually open: http://localhost:{port}/demo_dashboard.html")
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print(f"\n🛑 Server stopped")
            httpd.shutdown()

if __name__ == "__main__":
    serve_demo()