import os
import json
import threading
import time
from flask import Flask, render_template, request, jsonify, session
import logging

from cloudflare_manager import CloudflareManager, ProcessingSignals

# Configure logging
logging.basicConfig(level=logging.DEBUG)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-secret-key-change-in-production")

# Global variables for processing state
processing_state = {
    'active': False,
    'current': 0,
    'total': 0,
    'logs': [],
    'results': [],
    'thread': None
}

CONFIG_FILE = "config.json"

def load_config():
    """Load configuration from file"""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            app.logger.error(f"Error loading config: {e}")
            return {}
    return {}

def save_config(cfg):
    """Save configuration to file"""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception as e:
        app.logger.error(f"Error saving config: {e}")


class WebSignals(ProcessingSignals):
    """Web-based implementation of processing signals"""
    
    def __init__(self):
        super().__init__()
    
    def emit_log(self, message):
        """Add log message to global state"""
        global processing_state
        processing_state['logs'].append({
            'timestamp': time.strftime('%H:%M:%S'),
            'message': message
        })
        app.logger.info(f"CF Log: {message}")
    
    def emit_progress(self, current, total):
        """Update progress in global state"""
        global processing_state
        processing_state['current'] = current
        processing_state['total'] = total
        app.logger.debug(f"Progress: {current}/{total}")
    
    def emit_row(self, row_data):
        """Add result row to global state"""
        global processing_state
        processing_state['results'].append(row_data)
        app.logger.info(f"Result: {row_data['domain']} - {row_data['status']}")
    
    def emit_finished(self):
        """Mark processing as finished"""
        global processing_state
        processing_state['active'] = False
        app.logger.info("Processing finished")

@app.route('/')
def index():
    """Main page"""
    config = load_config()
    
    return render_template('index.html', 
                         config=config)

@app.route('/api/start_processing', methods=['POST'])
def start_processing():
    """Start domain processing"""
    global processing_state
    
    if processing_state['active']:
        return jsonify({'error': 'Processing already in progress'}), 400
    
    data = request.get_json()
    domains_text = data.get('domains', '').strip()
    email = data.get('email', '').strip()
    api_key = data.get('api_key', '').strip()
    dest_email = data.get('dest_email', '').strip()
    
    if not domains_text:
        return jsonify({'error': 'No domains provided'}), 400
    
    if not api_key:
        return jsonify({'error': 'API key is required'}), 400
    
    if not dest_email:
        return jsonify({'error': 'Destination email is required'}), 400
    
    # Parse domains
    domains = []
    for line in domains_text.split('\n'):
        domain = line.strip()
        if domain and '.' in domain:
            domains.append(domain)
    
    if not domains:
        return jsonify({'error': 'No valid domains found'}), 400
    
    # Save configuration
    config = {
        'email': email,
        'api_key': api_key,
        'dest_email': dest_email
    }
    save_config(config)
    
    # Reset processing state
    processing_state = {
        'active': True,
        'current': 0,
        'total': len(domains),
        'logs': [],
        'results': [],
        'thread': None
    }
    
    # Start processing in background thread
    signals = WebSignals()
    manager = CloudflareManager(domains, email, api_key, dest_email, signals)
    
    processing_state['thread'] = threading.Thread(target=manager.process_all_domains)
    processing_state['thread'].daemon = True
    processing_state['thread'].start()
    
    return jsonify({'success': True, 'total_domains': len(domains)})

@app.route('/api/status')
def get_status():
    """Get current processing status"""
    global processing_state
    
    return jsonify({
        'active': processing_state['active'],
        'current': processing_state['current'],
        'total': processing_state['total'],
        'logs': processing_state['logs'][-50:],  # Last 50 logs
        'results': processing_state['results']
    })

@app.route('/api/stop_processing', methods=['POST'])
def stop_processing():
    """Stop domain processing"""
    global processing_state
    
    if processing_state['active'] and processing_state['thread']:
        # Note: This is a graceful way to indicate stopping
        # The actual thread stopping would need to be implemented in the manager
        processing_state['active'] = False
        
    return jsonify({'success': True})

@app.route('/api/clear_results', methods=['POST'])
def clear_results():
    """Clear processing results"""
    global processing_state
    
    if not processing_state['active']:
        processing_state['logs'] = []
        processing_state['results'] = []
        processing_state['current'] = 0
        processing_state['total'] = 0
        
    return jsonify({'success': True})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
