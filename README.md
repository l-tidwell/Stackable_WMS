# Stackable_WMS
Web application to implement even workflow in shipping settings.

## Features

### User Authentication & Audit Trail
- **Login System**: All users must authenticate before accessing the system
- **Role-Based Access**: Admin and regular user roles with different permissions
- **User Attribution**: All stock and shipment changes are traced back to specific users
- **Audit Trail**: Complete history of inventory movements with user information

#### Default Users
- **Admin**: Username `admin` - Can manage users and perform all operations
- **Regular Users**: Can perform inventory operations but cannot manage users

#### User Management (Admin Only)
- Add new users with roles
- View all users and their activity
- Role-based permissions

### Stock Movement History
- **User Tracking**: Every inventory change shows which user made the change
- **Detailed Audit**: Timestamp, user, reason, source, and notes for each movement
- **Quick Edit**: GUI-like instant stock level updates with full audit trail
- **Movement Types**:
  - `shipment_checkin`: Items added from shipment processing
  - `manual_adjustment`: Stock adjustments via menu
  - `quick_edit`: Direct stock level changes

### Inventory Management
- Add new items
- Adjust stock levels (with user tracking)
- Quick edit stock levels
- View items by location
- Complete movement history

### Shipment Check-in
- PO-based shipment creation
- Barcode scanning with manual fallback
- Discrepancy detection
- User-attributed inventory additions

### PO Management
- Import POs from CSV/JSON
- View and manage purchase orders
- Automatic shipment creation from POs

### Reports & Export
- Export shipment data to Excel/CSV
- Comprehensive reporting capabilities

## Getting Started

1. Run the main application:
   ```bash
   python3 app.py
   ```

2. Open http://localhost:5000 in your browser.

3. Login with default admin credentials:
   - Username: `admin`

4. Add additional users from the web UI (admin only)

## Data Files
- `data/users.json`: User accounts and authentication data
- `data/stock_movements.json`: Complete audit trail of inventory changes
- `data/purchase_orders.json`: Purchase order database
- `data/inventory_items.json`: Inventory item database
- `data/shipments.json`: Shipment check-in data

## Project Layout
- `app.py`: Thin run entrypoint for local development
- `wms_app/web/routes.py`: Flask routes and request handlers
- `wms_app/services/warehouse.py`: Core warehouse/business logic
- `templates/`: HTML templates
- `static/`: CSS and static assets
- `data/`: JSON data files
- `stackable_demo.py`: Backward-compatible import shim (legacy path)
