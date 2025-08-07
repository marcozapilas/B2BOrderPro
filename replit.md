# Homend B2B Catalog

## Overview
This Flask-based B2B application serves as a product catalog and ordering system for Homend. It enables business customers to browse products from dynamic Excel-based catalogs, manage items in a persistent shopping cart, and submit order requests. The core purpose is to streamline the B2B ordering process, allowing for efficient product catalog updates and order management. The system aims to enhance customer experience by providing a user-friendly interface for product discovery and purchase, while offering robust backend tools for administration and data management.

## User Preferences
Preferred communication style: Simple, everyday language.

## System Architecture
The application is built on a Flask backend with Jinja2 templating, Bootstrap 5.3.0 for responsive UI, and vanilla JavaScript for interactivity. It processes product data from multi-sheet Excel files using Pandas, supporting dynamic catalog updates and standardization of varying column formats. Shopping cart functionality is session-based, and orders are managed through a robust system including client/server-side validation, JSON-based persistence (migrated to PostgreSQL), and confirmation with unique IDs. Key architectural decisions include a shift from file-based storage to PostgreSQL with SQLAlchemy ORM for improved data integrity and scalability, comprehensive admin and customer authentication systems, and an advanced banner management system. The design emphasizes responsive layouts across devices, with specific optimizations for mobile viewing.

### Key Components:
- **Data Processing**: Excel parser handling General Products & Textiles sheets, dynamic product loading, column mapping, and filtering.
- **Shopping Cart**: Session-based storage, dynamic updates, real-time calculations, and quantity management.
- **Order Management**: Validation, structured order generation, order storage (PostgreSQL), and confirmation.
- **File Upload**: Secure Excel file processing for dynamic catalog updates.
- **Image Handling**: Direct image link integration from Excel or robust image scraping capabilities.
- **Authentication**: Flask-Login based admin and customer authentication, with separate interfaces and role-based access.
- **Customer & Catalog Management**: Multi-catalog support with customer-specific assignments, public catalog options, and detailed customer profiles.
- **Proforma Invoice System**: Generation of professional, print-ready proforma invoices with VAT breakdown and company details.
- **Order Workflow**: 7-stage order status tracking from pending to dispatched, including payment receipt and dispatch tracking.
- **Chatbot System**: Advanced AI chatbot with product card integration, category-based product recommendations, and swipeable product displays.

## External Dependencies

### Python Packages:
- **Flask**: Web framework
- **Pandas**: Excel data manipulation
- **Openpyxl**: Excel file reading/writing
- **Gunicorn**: WSGI HTTP server
- **Psycopg2-binary**: PostgreSQL adapter
- **Email-validator**: Email validation
- **Werkzeug**: WSGI utilities and security
- **SQLAlchemy**: ORM for database interactions
- **sib-api-v3-sdk**: BREVO (Sendinblue) API integration

### Frontend Libraries (CDN):
- **Bootstrap**: UI framework
- **Font Awesome**: Icon library