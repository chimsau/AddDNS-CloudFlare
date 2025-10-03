# Cloudflare Email Routing Manager

## Overview

A web-based tool for managing email routing configurations across multiple Cloudflare domains. The application automates the process of setting up email forwarding by creating zones, configuring DNS records (MX and SPF), and establishing catch-all routing rules. Originally developed as a desktop PyQt5 application, it has been converted to a Flask web application with real-time progress tracking and persistent configuration management.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture
- **Technology**: Vanilla JavaScript with Bootstrap 5 dark theme
- **Real-time Updates**: Polling-based status updates for processing progress
- **Responsive Design**: Bootstrap grid system for mobile-friendly interface
- **State Management**: Client-side JavaScript class managing processing states

### Backend Architecture
- **Framework**: Flask web application with session management
- **Threading Model**: Background processing using Python threading for non-blocking operations
- **State Management**: Global processing state dictionary tracking active operations, progress, and results
- **Configuration Persistence**: JSON file-based storage for user preferences and forwarding mappings

### Processing Engine
- **Cloudflare Integration**: Custom CloudflareManager class handling API interactions
- **Batch Processing**: Sequential domain processing with progress tracking
- **Error Handling**: Comprehensive error logging and user feedback
- **DNS Configuration**: Automated MX record setup and SPF record management

### Data Storage
- **Configuration Files**: JSON-based storage for settings and forwarding maps
- **Session Storage**: Flask sessions for maintaining user state
- **File Structure**:
  - `config.json`: User preferences and API credentials
  - `forwarding_map.json`: Domain to email forwarding mappings

### API Design
- **RESTful Endpoints**: Flask routes for configuration, processing control, and status updates
- **Real-time Communication**: AJAX polling for progress updates
- **Error Responses**: Structured JSON error handling

## External Dependencies

### Third-party Services
- **Cloudflare API v4**: Primary integration for domain and email routing management
- **Email Routing Service**: Cloudflare's email forwarding infrastructure

### Frontend Libraries
- **Bootstrap 5**: UI framework with dark theme support
- **Font Awesome 6**: Icon library for enhanced user interface
- **Replit Bootstrap Theme**: Custom dark theme optimization

### Python Dependencies
- **Flask**: Web framework for request handling and templating
- **Requests**: HTTP client for Cloudflare API communication
- **Threading**: Built-in Python module for background processing

### DNS Configuration
- **Cloudflare MX Records**: Three-tier MX record setup with priority routing
- **SPF Records**: Automated SPF record creation for email authentication
- **Nameserver Management**: NS record retrieval and display functionality