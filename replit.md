# Homend B2B Catalog

## Overview

This is a Flask-based B2B product catalog and ordering application for Homend. The application allows business customers to browse products from Excel-based catalogs, add items to their cart, and submit order requests. The system supports dynamic catalog updates through Excel file uploads and maintains persistent shopping cart functionality.

## System Architecture

### Frontend Architecture
- **Template Engine**: Jinja2 with Flask for server-side rendering
- **CSS Framework**: Bootstrap 5.3.0 for responsive design
- **JavaScript**: Vanilla JavaScript for cart management and form validation
- **Icons**: Font Awesome 6.4.0 for UI elements

### Backend Architecture
- **Framework**: Flask 3.1.1 (Python web framework)
- **Session Management**: Flask sessions for cart persistence
- **File Processing**: Pandas for Excel file parsing and data manipulation
- **WSGI Server**: Gunicorn for production deployment

### Application Structure
```
├── app.py          # Flask application factory and configuration
├── main.py         # Application entry point
├── routes.py       # URL routing and view logic
├── utils.py        # Data processing utilities
├── templates/      # Jinja2 HTML templates
├── static/         # CSS, JavaScript, and assets
└── data/           # Excel file storage and sample data
```

## Key Components

### Data Processing Layer
- **Excel Parser**: Processes multi-sheet Excel files (General Products & Textiles)
- **Product Loader**: Handles dynamic product data loading with fallback to sample data
- **Column Mapping**: Standardizes varying Excel column formats to consistent internal structure
- **Data Filtering**: Supports category, sheet, and search-based product filtering

### Shopping Cart System
- **Session-based Storage**: Cart data persisted in Flask sessions
- **Dynamic Updates**: Real-time cart modifications without page refresh
- **Cart Calculations**: Automatic subtotal and total calculations
- **Quantity Management**: Input validation and stock consideration

### Order Management
- **Form Validation**: Client and server-side validation for order submissions
- **Order Generation**: Creates structured order records with timestamps
- **Order Storage**: JSON-based order persistence (file system)
- **Confirmation System**: Order confirmation with unique ID generation

### File Upload System
- **Secure Upload**: File validation and secure filename handling
- **Format Support**: Excel files (.xlsx, .xls) processing
- **Dynamic Catalog Updates**: Live catalog refresh upon successful upload

## Data Flow

1. **Product Loading**: Application loads products from Excel file or defaults to sample data
2. **Catalog Display**: Products filtered and rendered with pagination support
3. **Cart Operations**: Items added to session-based cart with quantity management
4. **Order Submission**: Customer information collected and validated
5. **Order Processing**: Cart contents combined with customer data, saved as JSON
6. **Confirmation**: Order ID generated and confirmation displayed

## External Dependencies

### Python Packages
- **Flask 3.1.1**: Web framework and routing
- **Pandas 2.3.0**: Excel file processing and data manipulation
- **Openpyxl 3.1.5**: Excel file reading/writing
- **Gunicorn 23.0.0**: WSGI HTTP server for production
- **Psycopg2-binary 2.9.10**: PostgreSQL adapter (prepared for future database integration)
- **Email-validator 2.2.0**: Email address validation
- **Werkzeug 3.1.3**: WSGI utilities and security

### Frontend Libraries (CDN)
- **Bootstrap 5.3.0**: UI framework and responsive design
- **Font Awesome 6.4.0**: Icon library for UI elements

## Deployment Strategy

### Development Environment
- **Runtime**: Python 3.11 with Nix package management
- **Hot Reload**: Gunicorn with reload flag for development
- **Debug Mode**: Flask debug mode enabled for development

### Production Deployment
- **Platform**: Replit autoscale deployment
- **WSGI Server**: Gunicorn with multiple workers
- **Process Management**: Replit workflow automation
- **Environment**: Production-ready with ProxyFix middleware

### Configuration Management
- **Session Security**: Environment-based secret key configuration
- **File Uploads**: Configured upload directory with security restrictions
- **Logging**: Structured logging for debugging and monitoring

## Recent Changes

### Karaca UK Catalog Integration (June 25, 2025)
- ✓ Loaded authentic Karaca UK product dataset (1,056 products)
- ✓ Mapped Turkish product names and categories accurately
- ✓ Extracted pricing from "PEŞİN KASA SATIŞ FİYATI" and "BP w/VAT" columns
- ✓ Integrated stock quantities from "Karaca Stok" data
- ✓ Preserved product links and markup percentages from Excel source
- ✓ Categories include: MUG, PASTA TAKIMI, TENCERE SETİ, TEKLİ SERVİS ÜRÜNLERİ

### Database Integration (June 25, 2025)
- ✓ Added PostgreSQL database with SQLAlchemy ORM
- ✓ Created database models: Product, Customer, Order, OrderItem, CatalogUpload
- ✓ Migrated from file-based storage to database storage
- ✓ Added admin panel with order management and statistics
- ✓ Enhanced catalog upload with database persistence
- ✓ Implemented proper customer relationship management

### Product Display Enhancement (June 25, 2025)
- ✓ Fixed product card layout issues and nested div problems
- ✓ Successfully loaded purchase prices (BP w/VAT) from Excel column P for all products
- ✓ Removed confidential stock information from customer view
- ✓ Implemented three-column pricing: Selling | Purchase | Markup
- ✓ Added product sorting by price, markup, and name (ascending/descending)
- ✓ Completed comprehensive image scraping from all Karaca UK product URLs
- ✓ Improved product card visual hierarchy and responsiveness
- ✓ All 1,056 products now display authentic pricing from Excel data
- ✓ Scraped authentic product images from Karaca UK website for all products
- ✓ Fixed purchase price data loading from BP w/VAT column for all products
- ✓ Resolved CARMEN TREND purchase price issue and completed comprehensive price rebuild
- ✓ Used direct SQL approach to fix ALL product purchase prices from Excel data
- ✓ Added pagination to catalog with 20/30/40/50 products per page options
- ✓ Updated markup calculation to use (selling/purchase - 1) * 100 formula
- ✓ Added data management with individual upload deletion functionality
- ✓ Removed markup percentage column from templates (auto-calculated)
- ✓ Created admin product management page for easy price editing
- ✓ Added bulk price update functionality with real-time markup calculation
- ✓ Built comprehensive image scraping system for Karaca UK product images
- ✓ Added search and sorting functionality to admin product management
- ✓ Implemented automatic image fallback handling for broken image links

### ERP Integration (June 25, 2025)
- ✓ Created ERP integration database schema
- ✓ Built base ERP integration service framework
- ✓ Implemented QuickBooks Online integration
- ✓ Implemented Xero accounting integration
- ✓ Added order and customer synchronization
- ✓ Created accounting entries tracking system

### Admin Authentication System (June 25, 2025)
- ✓ Implemented admin login/logout system
- ✓ Created admin dashboard with statistics
- ✓ Restricted data upload to admin users only
- ✓ Simplified Excel template format: SKU ADI, SKU NO, Category, Link, Selling Price, Purchase Price
- ✓ Added downloadable Excel template for admins
- ✓ Separated customer and admin interfaces
- ✓ Removed upload functionality from customer view completely
- ✓ Secured all admin features behind authentication (email: admin@homend.uk, password: admin123)
- ✓ Integrated custom Homend B2B logo throughout the application

### Manual Product Management (June 26, 2025)
- ✓ Added "Add Product" button to admin products page
- ✓ Created comprehensive product addition form modal
- ✓ Form includes all Excel template fields: Product Name, SKU, Category, Sheet Type, Selling Price, Purchase Price, Stock, Product Link
- ✓ Real-time markup calculation in add product form
- ✓ Automatic image scraping for manually added products
- ✓ SKU uniqueness validation to prevent duplicates
- ✓ Color-coded markup display (red<20%, yellow<50%, green≥50%)

### Best Seller Management (June 26, 2025)
- ✓ Added "Best Seller" checkbox column to admin products page
- ✓ Implemented AJAX toggle functionality for individual product Best Seller status
- ✓ Added is_best_seller boolean field to Product model and database
- ✓ Created REST API endpoint for toggling Best Seller status (/admin/products/{id}/toggle-bestseller)
- ✓ Added Best Seller checkbox to "Add Product" modal for new products
- ✓ Integrated Best Seller badges in customer catalog view with star icons
- ✓ Real-time visual feedback with success/error messages
- ✓ Database persistence and proper error handling

### Product Images Solution (June 26, 2025)
- ✓ Implemented working image scraper for Karaca UK product pages
- ✓ Multi-strategy scraping: Open Graph meta tags, JSON-LD structured data, Shopify CDN images
- ✓ Properly handles relative URLs and cleans Shopify image parameters
- ✓ Enhanced product card template with proper image fallback handling
- ✓ Added image validation and error handling for broken links
- ✓ Successfully scraped authentic product images from product_link URLs
- ✓ Products now display real product images from Karaca UK website
- ✓ Optimized batch processing system prevents timeouts and JSON errors
- ✓ Created reliable 5-product batch scraper with proper error handling
- ✓ Fixed JSON response format and database transaction management
- ✓ Admin dashboard "Scrape All Images" button works smoothly with progress tracking

### Chatbot Layout Complete Rebuild (June 27, 2025)
- ✓ Completely rebuilt chatbot UI/UX system due to persistent layout issues
- ✓ Created simple-chatbot.css and simple-chatbot.js with clean architecture
- ✓ Fixed critical layout problem: input bar remains at bottom after multiple messages
- ✓ Simple 500px modal with proper flex structure: header + messages (flex: 1) + input (fixed)
- ✓ Removed all height constraints and positioning hacks that caused layout shifting
- ✓ Enhanced English language enforcement in system prompts for better language switching
- ✓ Maintained Turkish/English dual language support and mobile responsiveness
- ✓ Replaced complex gradient styling with stable, production-ready layout

### Advanced Chatbot Product Cards System (June 27, 2025)
- ✓ Implemented swipeable product cards instead of long text responses
- ✓ Added CSS styling for horizontal scroll product cards with hover effects
- ✓ Created Best Seller badges and color-coded markup percentage indicators
- ✓ JavaScript product card generation with real product data (SKU, price, margin, category)
- ✓ Backend integration to provide product card data alongside AI responses
- ✓ Enhanced system prompts to properly identify Best Seller products
- ✓ Removed problematic fallback systems that provided incorrect product information
- ✓ Cards display: product image, name, SKU, price, markup percentage, category, Best Seller status

### Smart Category-Based Product Cards (June 27, 2025)
- ✓ Enhanced chatbot to show product cards for any category query
- ✓ Automatic category detection: tencere, fincan, pasta, bardak keywords
- ✓ Intelligent response override to replace long ChatGPT text with concise category introductions
- ✓ Product cards now clickable with direct links to Karaca UK product pages
- ✓ Added "🔗 Karaca UK sayfasına git" hint for clickable cards
- ✓ Fixed mobile catalog grid layout from single column to proper 2-column responsive design

### Complete Responsive Design Overhaul (June 27, 2025)
- ✓ Web layout: 4 cards side by side with proper spacing (col-lg-3)
- ✓ Mobile layout: Full-width horizontal cards with image left, content right
- ✓ Mobile cards use edge-to-edge layout with 35/65 image/content ratio
- ✓ "Selling Price" instead of "Sell" for clarity
- ✓ Gray color for buy prices (#6c757d) for better readability
- ✓ Compact padding and responsive font sizes
- ✓ Bootstrap row/col padding optimized for full-width mobile cards
- ✓ Professional hover effects and smooth transitions
- ✓ Mobile-optimized horizontal layout maximizes screen real estate

### Chatbot Product Cards Optimization (June 27, 2025)
- ✓ Converted chatbot cards to compact horizontal layout
- ✓ Fixed card height at max 100px to prevent excessive vertical space
- ✓ Reduced image size to 70px for better proportions
- ✓ Optimized text sizing: title 11px, SKU 9px, price 13px
- ✓ Enhanced content centering with flexbox justify-content
- ✓ Removed unnecessary margins and spacing for compact design
- ✓ Cards now use 30/70 image/content ratio effectively

### Mobile Layout Comprehensive Fix (June 27, 2025)
- ✓ Fixed mobile card layout with proper full-width design
- ✓ Image fixed at 90px width for consistent proportions
- ✓ Improved button visibility and accessibility 
- ✓ Enhanced text sizing: title 0.9rem, price 0.8rem for readability
- ✓ Fixed add-to-cart buttons with proper height (34px) and spacing
- ✓ Ensured proper vertical spacing between cards (0.75rem margin)
- ✓ Separated desktop and mobile styles to prevent conflicts
- ✓ All buttons now fully visible and functional on mobile devices

### Complete Responsive System Optimization (June 28, 2025)
- ✓ Created unified optimized-responsive.css for both desktop and mobile
- ✓ Single product card template that adapts to all screen sizes
- ✓ CSS Grid system: 4 columns desktop, 2 tablet, 1 mobile
- ✓ Desktop: Vertical card layout with hover effects and 420px height
- ✓ Mobile: Horizontal card layout with 85px image and compact pricing
- ✓ Eliminated dual template complexity and CSS conflicts
- ✓ Professional gradient effects and smooth transitions
- ✓ Optimized typography and spacing for all devices
- ✓ Best Seller badges with responsive sizing

### Complete Design Rebuild (June 28, 2025)
- ✓ Completely rebuilt design system from scratch due to persistent responsive issues
- ✓ Created new-style.css with modern CSS Grid and professional styling
- ✓ Implemented new-index.html template with clean, professional layout
- ✓ Added Inter font family and gradient design elements
- ✓ Perfect responsive system: CSS Grid auto-fill with minmax(280px, 1fr)
- ✓ Mobile responsive: Horizontal card layout with image left, content right
- ✓ AJAX cart functionality with smooth loading states
- ✓ Professional color scheme with #f8fafc background and clean shadows
- ✓ Modern product cards with hover animations and proper image handling
- ✓ User-requested header change: "Product Catalog" instead of "Professional Product Catalog"

### Customer Authentication System (June 28, 2025)
- ✓ Implemented Flask-Login authentication system with Customer model
- ✓ Created customer registration and login pages with professional UI/UX
- ✓ Added password hashing with werkzeug security for safe storage
- ✓ Built customer dashboard with order statistics and recent orders display
- ✓ Implemented customer profile page with account information
- ✓ Created customer orders page with pagination and order history
- ✓ Updated database schema with password_hash, is_admin, is_active fields
- ✓ Integrated admin/customer dual login system (admin@homend.uk / admin123)
- ✓ Added modern navigation with user dropdown and logout functionality
- ✓ Protected all customer routes with @login_required decorator
- ✓ Maintained existing admin system while adding customer authentication
- ✓ Fixed authentication database query issues and relationship problems
- ✓ Updated currency display from USD ($) to GBP (£) across all templates
- ✓ Resolved admin login authentication conflicts between old and new systems

### Simplified Checkout Process (June 29, 2025)
- ✓ Removed customer information form from checkout page
- ✓ Simplified checkout to only include order notes field
- ✓ Customer information now automatically pulled from authenticated user
- ✓ Updated backend to use save_order_for_user function with current_user data
- ✓ Fixed JavaScript validation for simplified checkout form
- ✓ Created clickable order ID links throughout customer interface
- ✓ Added customer order detail page (/customer/order/<order_id>)
- ✓ Order confirmation page updated for new database model structure
- ✓ Fixed database relationships between Customer, Order, and OrderItem models
- ✓ Fixed order confirmation template issue - now uses customer navigation instead of admin
- ✓ Added print logo functionality to order confirmation and order detail pages
- ✓ Order confirmation now restricted to authenticated customers viewing only their own orders

### Complete Payment Receipt and Dispatch System (June 29, 2025)
- ✓ Customer payment receipt upload for proforma_uploaded orders
- ✓ PDF, JPG, PNG file support with validation and preview functionality
- ✓ Payment receipt upload automatically moves orders to payment_received status
- ✓ Admin payment receipt viewing with download and preview options
- ✓ Admin dispatch system with tracking ID modal and form validation
- ✓ Added tracking_id and dispatch_notes fields to Order model
- ✓ Admin can mark payment_received orders as dispatched with tracking information
- ✓ Complete email notification system for dispatch with tracking details
- ✓ Customer tracking information display on order detail page
- ✓ Copy tracking ID functionality for customer convenience
- ✓ Enhanced order management interface with payment receipt visibility
- ✓ Complete 7-stage order workflow: pending → admin_reviewing → customer_approval → admin_approved → proforma_uploaded → payment_received → dispatched

### Order Pricing System Fix (July 15, 2025)
- ✓ Fixed customer cart to display purchase prices (buy prices) instead of selling prices
- ✓ Updated cart display, checkout calculations, and order submission to use purchase_price
- ✓ Corrected all existing order totals in database to reflect purchase prices
- ✓ Fixed order_items table to store correct unit_price and subtotal using purchase_price
- ✓ Updated 69 order items and 13 orders with correct pricing
- ✓ Customer and admin order views now show accurate buy price totals

### Professional Proforma Invoice System (July 15, 2025)
- ✓ Created professional proforma invoice template with Homend UK company details
- ✓ Company information: Unit 10B, Viscount Way, Swindon SN3 4TN, VAT NR GB431756496, Tel 0 8000 448181
- ✓ Classic proforma format: company info, customer details, product list, VAT breakdown
- ✓ Added Print Proforma buttons to admin order management and order review pages
- ✓ Dual unit price columns: Unit Price (Excl. VAT) and Unit Price (Incl. VAT) with 20% VAT calculation
- ✓ Customized Terms & Conditions per user requirements
- ✓ Fixed Decimal/float conversion issues for proper template rendering
- ✓ Professional print-ready layout with proper styling and branding

### Customer Profile Enhancement System (July 15, 2025)
- ✓ Extended Customer model with company information fields (VAT number, address, city, country, registration no, tax ID)
- ✓ Added 7 new database columns to customers table via SQL migration
- ✓ Enhanced customer profile view to display all company information
- ✓ Created customer profile edit page with form validation and country dropdown
- ✓ Added Edit Profile buttons to customer dashboard and navigation dropdown
- ✓ Updated proforma invoice to include customer company details (VAT, address, registration info)
- ✓ Implemented complete customer profile management workflow

### BREVO Email Service Integration (June 29, 2025)
- ✓ Replaced SendGrid with BREVO API for all email notifications
- ✓ Integrated sib-api-v3-sdk package for BREVO communication
- ✓ Professional HTML email templates for proforma, dispatch, and status notifications
- ✓ Fixed IP address authorization issue (34.82.125.73) for BREVO API access
- ✓ Confirmed dispatch email notifications working successfully
- ✓ All order status change notifications now use BREVO service
- ✓ Added BCC to fatih.kilickiran@homend.uk for all outgoing emails
- ✓ Fixed email URL issue - replaced placeholder domain with dynamic Replit URL
- ✓ Added get_base_url() function for automatic URL detection
- ✓ Test endpoint /admin/test-email-url confirms emails work with correct links

### Order ID Clickable Links System (June 29, 2025)
- ✓ Made all order IDs clickable links in admin order management interface
- ✓ Order IDs in all tabs (pending, reviewing, approved, advanced stages) link to order detail
- ✓ Customer order IDs already clickable linking to order detail pages
- ✓ Improved navigation throughout admin and customer interfaces
- ✓ Review Actions now only displayed for orders in pending/admin_reviewing status
- ✓ Conditional display prevents inappropriate actions on completed orders

### Admin Order Review Pricing Fix (June 29, 2025)
- ✓ Fixed Unit Price column to display purchase_price instead of selling_price
- ✓ Updated subtotal calculations to use purchase_price * quantity formula
- ✓ Order total now correctly shows purchase_price based calculations
- ✓ Add Product modal shows purchase_price for accurate admin pricing
- ✓ JavaScript calculations updated to use purchase_price for real-time updates
- ✓ Admin now sees exactly what customers will pay for each order

### Security Hardening and Credential Management (July 2, 2025)
- ✓ Conducted comprehensive security audit of all source files
- ✓ Confirmed no hardcoded API keys in JavaScript files (frontend secure)
- ✓ Verified proper environment variable usage in Python backend
- ✓ Updated admin_auth.py to use environment variables for credentials
- ✓ Cleaned DEPLOYMENT_GUIDE.md to remove sensitive example values
- ✓ Replaced hardcoded passwords and API key examples with safe placeholders
- ✓ Maintained deployment documentation value while preventing security scanner alerts
- ✓ All secrets now properly managed through environment variables and Replit secrets

### Direct Image Link Integration (July 7, 2025)
- ✓ Added Image Link column to Excel template system
- ✓ Updated utils.py to process direct image URLs from template
- ✓ Modified database operations to store image_url from Excel input
- ✓ Enhanced template validation to include Image Link as required column
- ✓ Updated admin download template with example Shopify CDN URLs
- ✓ Eliminated need for image scraping when direct URLs provided
- ✓ Maintained product link functionality for Karaca UK website navigation
- ✓ Template now includes: SKU ADI, SKU NO, Category, Link, Image Link, Selling Price, Purchase Price

### New Order Email Notification System (July 7, 2025)
- ✓ Implemented automatic email notifications for new orders
- ✓ Professional HTML template with complete order details
- ✓ Email sent to fatih.kilickiran@homend.uk and hakan.kocer@homend.uk
- ✓ Includes customer information, product list, total amount
- ✓ Direct admin panel link for order review
- ✓ BREVO API integration with proper error handling
- ✓ Fixed return_credit_balance database field for checkout compatibility
- ✓ Email system successfully tested and operational

### Chatbot Restriction and System Cleanup (July 7, 2025)
- ✓ Restricted chatbot to only appear on customer catalog pages (index route)
- ✓ Chatbot hidden from all admin pages and admin users
- ✓ Removed image scraping functionality completely from admin dashboard
- ✓ Updated Excel template to use direct "Image Link" column for Shopify CDN URLs
- ✓ Added order history protection - only products deleted, never order data
- ✓ Fixed JavaScript syntax errors in base template
- ✓ Resolved order subtotal calculation issues with proper order items
- ✓ Enhanced null value handling in customer authentication data

### Critical Database Fix and Product Reload (July 7, 2025)
- ✓ Identified complete data loss - products table was empty despite catalog showing 924 products
- ✓ Excel file "replit_katalog_upload_07.07.2025.xlsx" confirmed 924 products with correct structure
- ✓ Manual catalog reload script created and executed successfully
- ✓ All 924 products restored to database with proper catalog_id linking (ID: 6)
- ✓ Fixed JavaScript ReferenceError for deleteUpload function in admin templates
- ✓ Updated catalog products_count to reflect actual database state
- ✓ Verified product-catalog relationships and customer catalog assignment system

### "Tüm Herkes" (Everyone) Catalog Access System (July 7, 2025)
- ✓ Added is_public field to CatalogUpload model for universal catalog access
- ✓ Enhanced customer catalog filtering to include both assigned and public catalogs
- ✓ Created admin interface checkbox for "Tüm Herkes (Genel Erişim)" setting
- ✓ Implemented AJAX toggle functionality for public catalog status
- ✓ Added /admin/catalog/{id}/toggle-public API endpoint for status updates
- ✓ New members automatically see public catalogs without manual assignment
- ✓ Combined assigned + public catalog access in main product filtering logic
- ✓ Updated templates with visual indicators and real-time status updates

### Advanced Banner Management & Excel Upload System (July 7, 2025)
- ✓ Created comprehensive Banner database model with 4 link types
- ✓ Enhanced mobile banner display with visible captions on all devices
- ✓ Professional admin banner management interface with advanced features
- ✓ Multiple banner link types: Single Product, Category Filter, Best Sellers, Multi-Product Selection
- ✓ Smart product search across entire database (11 Homend products found with "homend" search)
- ✓ Multi-product selection system with badge interface and product picker
- ✓ Category-based banner filtering for product groups (MUG, PASTA TAKIMI, etc.)
- ✓ Best Sellers banner linking to filtered catalog pages
- ✓ Mobile-responsive carousel with desktop and mobile captions
- ✓ Enhanced click routing: external product links vs internal catalog filters
- ✓ Database model extensions: link_type, filter_value, selected_products fields
- ✓ Advanced banner creation with product picker and multi-selection
- ✓ Complete banner management CRUD operations with edit functionality
- ✓ Real-time product search API working across all 924 products
- ✓ Excel upload system with downloadable template
- ✓ Banner Excel template: Banner Adı, Banner Türü, Hedef Değer, Görsel URL, Sıralama
- ✓ Multi-product banner support for Homend product collections
- ✓ Edit buttons functional with modal-based banner updating
- ✓ JavaScript fixes for banner management interface

### Customer-Catalog Assignment System (July 7, 2025)
- ✓ Complete multi-catalog support with CustomerCatalogAssignment model
- ✓ Database schema: catalog_id in products, customer_catalog_assignments table
- ✓ Enhanced CatalogUpload model with catalog_name, uploaded_by, notes fields
- ✓ Customer-specific catalog filtering in main index route
- ✓ Admin catalog management interface with visual catalog cards
- ✓ Catalog upload with naming system and proper product linking
- ✓ Customer assignment/removal with AJAX functionality
- ✓ Each customer sees only their assigned product catalogs
- ✓ Multiple catalog support - different customers see different products
- ✓ Admin catalog deletion with cascade product and assignment removal
- ✓ Catalog statistics and assignment tracking in admin interface
- ✓ Test customer created and assigned to default catalog (924 products)
- ✓ Menu integration in admin dashboard for easy access
- ✓ Unique SKU per catalog system to prevent conflicts

### Database Schema
- **Products**: SKU, name, pricing, category, stock with sheet classification
- **Customers**: Company details, contact information with order history
- **Orders**: Order tracking with customer relationships and status management  
- **Order Items**: Detailed line items with product references and pricing
- **Catalog Uploads**: Audit trail for catalog updates and product counts

## Changelog

```
Changelog:
- June 25, 2025. Database integration completed
- June 25, 2025. Initial setup
```

## User Preferences

```
Preferred communication style: Simple, everyday language.
```