#!/usr/bin/env python3
"""
Warehouse Management System (WMS)
A basic system for managing warehouse inventory and operations.
"""

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional
from datetime import datetime
import hashlib
import json
import csv
from pathlib import Path

# Resolve the project data directory from the package location.
_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
_DATA_DIR.mkdir(exist_ok=True)


@dataclass
class Item:
    """Represents a warehouse inventory item (operational data only)."""
    item_id: str  # SKU
    name: str
    quantity: int
    location: str
    # NOTE: Pricing is stored in POItem (PO-specific), not here (inventory-specific)


@dataclass
class POItem:
    """Represents an item on a Purchase Order (PO-specific financial data)."""
    id: str  # Unique ID for this po_item record
    po_number: str  # Foreign key to PurchaseOrder
    sku: str  # Links to inventory
    qty_ordered: int = 0
    qty_shipped: int = 0
    expected_quantity: int = 0  # Remaining to receive
    received_quantity: int = 0  # Already received
    item_code: str = ""  # Vendor item code
    description: str = ""  # Item description
    pack_quantity: int = 1
    unit_price: float = 0.0  # Cost from this vendor
    total_price: float = 0.0
    adjustments: str = ""


@dataclass
class PurchaseOrder:
    """Represents a purchase order from a vendor."""
    po_number: str
    vendor: str = ""
    order_date: Optional[str] = None
    expected_delivery: Optional[str] = None
    status: str = "open"  # open, partial, closed
    items: Dict[str, 'POItem'] = field(default_factory=dict)  # SKU: POItem
    source_file: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class Shipment:
    """Represents an incoming shipment for check-in."""
    shipment_id: str
    po_number: Optional[str] = None  # Link to PO
    invoice_number: Optional[str] = None  # Optional invoice reference
    expected_items: Dict[str, int] = field(default_factory=dict)  # SKU: expected_quantity
    arrival_time: Optional[datetime] = None
    scanned_items: Dict[str, int] = field(default_factory=dict)
    unexpected_items: Dict[str, int] = field(default_factory=dict)
    status: str = "pending"  # pending, in_progress, checked_in, discrepancies


@dataclass
class User:
    """Represents a system user for authentication and audit trails."""
    user_id: str
    username: str
    full_name: str
    password_hash: str = ""
    role: str = "user"  # user, admin
    is_active: bool = True
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_login: Optional[str] = None


@dataclass
class StockMovement:
    """Represents a stock level change for audit trail."""
    item_id: str
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    previous_quantity: int = 0
    new_quantity: int = 0
    change_amount: int = 0
    reason: str = ""  # shipment_checkin, manual_adjustment, quick_edit, etc.
    source: str = ""  # PO number, shipment ID, user input, etc.
    user_id: str = ""  # User who made the change
    user_note: str = ""


class UserManager:
    """Manages user authentication and user data."""
    
    def __init__(self, users_file=None):
        self.users_file = Path(users_file) if users_file else _DATA_DIR / "users.json"
        self.users: Dict[str, User] = {}
        self.current_user: Optional[User] = None
        self.load_users()
        self.create_default_admin()

    @staticmethod
    def _hash_password(password: str) -> str:
        """Return SHA-256 hash for a plaintext password."""
        return hashlib.sha256(password.encode("utf-8")).hexdigest()
    
    def load_users(self) -> None:
        """Load users from JSON file."""
        if self.users_file.exists():
            try:
                needs_save = False
                with open(self.users_file, 'r') as f:
                    data = json.load(f)
                    for user_id, user_data in data.items():
                        if not user_data.get('password_hash'):
                            # Backward-compatible migration for older user records.
                            # Default password for migrated users is their username.
                            username = user_data.get('username', '')
                            user_data['password_hash'] = self._hash_password(username)
                            needs_save = True
                        self.users[user_id] = User(**user_data)
                print(f"Loaded {len(self.users)} users.")
                if needs_save:
                    self.save_users()
                    print("Migrated users.json to include password hashes.")
            except Exception as e:
                print(f"Error loading users: {e}")
    
    def save_users(self) -> None:
        """Save users to JSON file."""
        try:
            data = {}
            for user_id, user in self.users.items():
                data[user_id] = {
                    'user_id': user.user_id,
                    'username': user.username,
                    'full_name': user.full_name,
                    'password_hash': user.password_hash,
                    'role': user.role,
                    'is_active': user.is_active,
                    'created_at': user.created_at,
                    'last_login': user.last_login
                }
            with open(self.users_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving users: {e}")
    
    def create_default_admin(self) -> None:
        """Create default admin user if no users exist."""
        if not self.users:
            admin = User(
                user_id="ADMIN001",
                username="admin",
                full_name="System Administrator",
                password_hash=self._hash_password("admin"),
                role="admin"
            )
            self.users[admin.user_id] = admin
            self.save_users()
            print("Created default admin user (username: admin, password: admin)")
    
    def authenticate(self, username: str, password: str) -> Optional[User]:
        """Authenticate a user by username and password."""
        hashed = self._hash_password(password)
        for user in self.users.values():
            if user.username == username and user.is_active and user.password_hash == hashed:
                user.last_login = datetime.now().isoformat()
                self.save_users()
                return user
        return None
    
    def login(self, username: str, password: str) -> bool:
        """Login a user and set as current user."""
        user = self.authenticate(username, password)
        if user:
            self.current_user = user
            print(f"Welcome, {user.full_name} ({user.role})!")
            return True
        print("Invalid username/password or inactive user.")
        return False
    
    def logout(self) -> None:
        """Logout current user."""
        if self.current_user:
            print(f"Goodbye, {self.current_user.full_name}!")
            self.current_user = None
        else:
            print("No user currently logged in.")
    
    def get_current_user_id(self) -> str:
        """Get current user's ID."""
        return self.current_user.user_id if self.current_user else ""
    
    def _generate_user_id(self) -> str:
        """Generate a new unique user ID without reusing deleted IDs."""
        existing_numbers = [
            int(uid[4:])
            for uid in self.users.keys()
            if uid.startswith("USER") and uid[4:].isdigit()
        ]
        next_number = max(existing_numbers, default=0) + 1
        return f"USER{next_number:03d}"
    
    def add_user(self, username: str, full_name: str, role: str = "user", password: str = "") -> bool:
        """Add a new user (admin only)."""
        if not self.current_user or self.current_user.role != "admin":
            print("Only administrators can add users.")
            return False

        if not password:
            print("Password cannot be blank.")
            return False
        
        # Generate user ID
        user_id = self._generate_user_id()
        
        # Check if username already exists
        for user in self.users.values():
            if user.username == username:
                print(f"Username '{username}' already exists.")
                return False
        
        new_user = User(
            user_id=user_id,
            username=username,
            full_name=full_name,
            password_hash=self._hash_password(password),
            role=role
        )
        self.users[user_id] = new_user
        self.save_users()
        print(f"User '{username}' added successfully with ID {user_id}.")
        return True
    
    def list_users(self) -> List[User]:
        """List all users."""
        return list(self.users.values())

    def set_user_password(self, user_id: str, new_password: str) -> bool:
        """Set a user's password hash (admin only)."""
        if not self.current_user or self.current_user.role != "admin":
            print("Only administrators can change passwords.")
            return False
        if not new_password:
            print("Password cannot be blank.")
            return False
        user = self.users.get(user_id)
        if not user:
            print(f"User {user_id} not found.")
            return False

        user.password_hash = self._hash_password(new_password)
        self.save_users()
        return True


class PurchaseOrderDatabase:
    """Manages PO storage and retrieval using JSON."""
    
    def __init__(self, db_path=None):
        self.db_path = Path(db_path) if db_path else _DATA_DIR / "purchase_orders.json"
        self.orders: Dict[str, PurchaseOrder] = {}
        self.load()
    
    def load(self) -> None:
        """Load POs from JSON file."""
        if self.db_path.exists():
            try:
                with open(self.db_path, 'r') as f:
                    data = json.load(f)
                    for po_num, po_data in data.items():
                        items = {}
                        for sku, item_data in po_data.get('items', {}).items():
                            # Convert to POItem, handling both old dict format and new POItem format
                            if isinstance(item_data, dict):
                                items[sku] = self.normalize_po_item(item_data, sku, po_num)
                            else:
                                items[sku] = item_data

                        po = PurchaseOrder(
                            po_number=po_num,
                            vendor=po_data.get('vendor', ''),
                            order_date=po_data.get('order_date'),
                            expected_delivery=po_data.get('expected_delivery'),
                            status=po_data.get('status', 'open'),
                            items=items,
                            source_file=po_data.get('source_file'),
                            created_at=po_data.get('created_at', datetime.now().isoformat())
                        )
                        self.update_po_status(po)
                        self.orders[po_num] = po
                print(f"Loaded {len(self.orders)} POs from database.")
            except Exception as e:
                print(f"Error loading PO database: {e}")
    
    def save(self) -> None:
        """Save POs to JSON file."""
        try:
            data = {}
            for po_num, po in self.orders.items():
                # Convert POItem objects back to dicts for JSON serialization
                items_dict = {}
                for sku, po_item in po.items.items():
                    if isinstance(po_item, POItem):
                        items_dict[sku] = po_item.__dict__
                    else:
                        items_dict[sku] = po_item
                
                data[po_num] = {
                    'po_number': po.po_number,
                    'vendor': po.vendor,
                    'order_date': po.order_date,
                    'expected_delivery': po.expected_delivery,
                    'status': po.status,
                    'items': items_dict,
                    'source_file': po.source_file,
                    'created_at': po.created_at
                }
            with open(self.db_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving PO database: {e}")
    
    def add_po(self, po: PurchaseOrder) -> bool:
        """Add a PO to the database."""
        if po.po_number in self.orders:
            print(f"PO {po.po_number} already exists.")
            return False
        self.orders[po.po_number] = po
        self.save()
        return True
    
    def get_po(self, po_number: str) -> Optional[PurchaseOrder]:
        """Retrieve a PO by number."""
        return self.orders.get(po_number)

    def normalize_po_item(self, item_data: dict, sku: str = '', po_number: str = '') -> 'POItem':
        """Convert dict data to POItem object with normalized quantities."""
        qty_ordered = int(item_data.get('qty_ordered', item_data.get('expected_quantity', 0) or 0))
        qty_shipped = int(item_data.get('qty_shipped', 0))
        expected_quantity = int(item_data.get('expected_quantity', max(qty_ordered - qty_shipped, 0)))
        received_quantity = int(item_data.get('received_quantity', 0))

        # Generate unique ID for this po_item
        item_id = item_data.get('id', f"{po_number}-{sku}")

        return POItem(
            id=item_id,
            po_number=po_number,
            sku=sku,
            qty_ordered=qty_ordered,
            qty_shipped=qty_shipped,
            expected_quantity=expected_quantity,
            received_quantity=received_quantity,
            item_code=item_data.get('item_code', ''),
            description=item_data.get('description', ''),
            pack_quantity=int(item_data.get('pack_quantity', 1)),
            unit_price=float(item_data.get('unit_price', 0.0)),
            total_price=float(item_data.get('total_price', 0.0)),
            adjustments=item_data.get('adjustments', '')
        )

    def update_po_status(self, po: PurchaseOrder) -> None:
        """Update PO status based on received versus expected item quantities."""
        if not po.items:
            po.status = "open"
            return

        received_any = any(item.received_quantity > 0 for item in po.items.values())
        all_received = all(item.received_quantity >= item.expected_quantity for item in po.items.values())

        if all_received:
            po.status = "closed"
        elif received_any:
            po.status = "partial"
        else:
            po.status = "open"

    def find_po_item(self, po_number: str, sku: str) -> Optional['POItem']:
        """Find a PO item by PO number and SKU."""
        po = self.get_po(po_number)
        if not po:
            return None
        return po.items.get(sku)

    def receive_po_item(self, po_number: str, sku: str, qty: int) -> bool:
        """Record received quantity for a PO item."""
        po = self.get_po(po_number)
        if not po:
            return False

        po_item = po.items.get(sku)
        if not po_item:
            return False

        # Update received quantity
        po_item.received_quantity = po_item.received_quantity + qty
        self.update_po_status(po)
        self.save()
        return True

    def list_pos(self) -> List[PurchaseOrder]:
        """List all POs."""
        return list(self.orders.values())

    def list_po_numbers_in_file(self, file_path: str) -> List[str]:
        """Return unique PO numbers present in an import file (CSV/JSON)."""
        path = Path(file_path)
        po_numbers = []
        seen = set()
        try:
            if path.suffix.lower() == '.csv':
                with open(path, 'r') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        po_num = row.get('PO#', '').strip()
                        if po_num and po_num not in seen:
                            seen.add(po_num)
                            po_numbers.append(po_num)
            elif path.suffix.lower() == '.json':
                with open(path, 'r') as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    for po_num in data.keys():
                        po_num = str(po_num).strip()
                        if po_num and po_num not in seen:
                            seen.add(po_num)
                            po_numbers.append(po_num)
        except Exception as e:
            print(f"Error reading PO numbers from file: {e}")
        return po_numbers

    def _apply_duplicate_mode(self, incoming: PurchaseOrder, duplicate_mode: str) -> bool:
        """Apply duplicate handling mode for an incoming PO.

        Returns True if the incoming PO was applied (new or modified), else False.
        """
        existing = self.orders.get(incoming.po_number)
        if not existing:
            self.orders[incoming.po_number] = incoming
            return True

        if duplicate_mode == "skip":
            return False

        if duplicate_mode == "overwrite":
            self.orders[incoming.po_number] = incoming
            return True

        if duplicate_mode == "update":
            # Update PO header fields when provided by import.
            if incoming.vendor:
                existing.vendor = incoming.vendor
            if incoming.order_date:
                existing.order_date = incoming.order_date
            if incoming.expected_delivery:
                existing.expected_delivery = incoming.expected_delivery
            if incoming.source_file:
                existing.source_file = incoming.source_file

            # Merge items by SKU while preserving received quantities.
            for sku, incoming_item in incoming.items.items():
                existing_item = existing.items.get(sku)
                if existing_item:
                    preserved_received = existing_item.received_quantity
                    existing_item.qty_ordered = incoming_item.qty_ordered
                    existing_item.qty_shipped = incoming_item.qty_shipped
                    existing_item.expected_quantity = incoming_item.expected_quantity
                    existing_item.item_code = incoming_item.item_code
                    existing_item.description = incoming_item.description
                    existing_item.pack_quantity = incoming_item.pack_quantity
                    existing_item.unit_price = incoming_item.unit_price
                    existing_item.total_price = incoming_item.total_price
                    existing_item.adjustments = incoming_item.adjustments
                    existing_item.received_quantity = preserved_received
                else:
                    existing.items[sku] = incoming_item

            self.update_po_status(existing)
            return True

        raise ValueError("duplicate_mode must be one of: skip, update, overwrite")
    
    def import_csv(self, csv_path: str, duplicate_mode: str = "skip") -> int:
        """Import POs from CSV.

        duplicate_mode:
          - skip: keep existing POs unchanged
          - update: merge imported data into existing POs, preserving received quantities
          - overwrite: replace existing PO records with imported data
        """
        count = 0
        try:
            if duplicate_mode not in {"skip", "update", "overwrite"}:
                raise ValueError("duplicate_mode must be one of: skip, update, overwrite")

            parsed_pos: Dict[str, PurchaseOrder] = {}
            with open(csv_path, 'r') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    po_num = row.get('PO#', '').strip()
                    if not po_num:
                        continue

                    if po_num not in parsed_pos:
                        parsed_pos[po_num] = PurchaseOrder(
                            po_number=po_num,
                            vendor=row.get('Vendor', ''),
                            order_date=row.get('OrderDate'),
                            expected_delivery=row.get('ExpectedDelivery'),
                            source_file=csv_path
                        )

                    current_po = parsed_pos[po_num]

                    # Add item to PO
                    sku = row.get('SKU', '').strip()
                    if sku:
                        qty_ordered = int(row.get('QuantityOrdered', 0) or 0)
                        qty_shipped = int(row.get('QuantityShipped', 0) or 0)
                        po_item = POItem(
                            id=f"{po_num}-{sku}",
                            po_number=po_num,
                            sku=sku,
                            qty_ordered=qty_ordered,
                            qty_shipped=qty_shipped,
                            expected_quantity=max(qty_ordered - qty_shipped, 0),
                            received_quantity=0,
                            item_code=row.get('ItemCode', ''),
                            description=row.get('Description', ''),
                            pack_quantity=int(row.get('PackQuantity', 1)),
                            unit_price=float(row.get('UnitPrice', 0)),
                            total_price=float(row.get('TotalPrice', 0)),
                            adjustments=row.get('Adjustments', '')
                        )
                        current_po.items[sku] = po_item

            for po in parsed_pos.values():
                self.update_po_status(po)
                if self._apply_duplicate_mode(po, duplicate_mode):
                    count += 1

            self.save()
            print(f"Imported/updated {count} POs from {csv_path} (mode={duplicate_mode})")
            return count
        except Exception as e:
            print(f"Error importing CSV: {e}")
            return 0
    
    def import_json(self, json_path: str, duplicate_mode: str = "skip") -> int:
        """Import POs from JSON.

        duplicate_mode:
          - skip: keep existing POs unchanged
          - update: merge imported data into existing POs, preserving received quantities
          - overwrite: replace existing PO records with imported data
        """
        count = 0
        try:
            if duplicate_mode not in {"skip", "update", "overwrite"}:
                raise ValueError("duplicate_mode must be one of: skip, update, overwrite")

            with open(json_path, 'r') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    # Format: {"PO001": {"vendor": "...", "items": {...}}}
                    for po_num, po_data in data.items():
                        items = {}
                        for sku, item_data in po_data.get('items', {}).items():
                            if isinstance(item_data, dict):
                                items[sku] = self.normalize_po_item(item_data, sku, po_num)
                            else:
                                items[sku] = item_data

                        po = PurchaseOrder(
                            po_number=po_num,
                            vendor=po_data.get('vendor', ''),
                            order_date=po_data.get('order_date'),
                            expected_delivery=po_data.get('expected_delivery'),
                            status=po_data.get('status', 'open'),
                            items=items,
                            source_file=json_path
                        )
                        self.update_po_status(po)
                        if self._apply_duplicate_mode(po, duplicate_mode):
                            count += 1
            self.save()
            print(f"Imported/updated {count} POs from {json_path} (mode={duplicate_mode})")
            return count
        except Exception as e:
            print(f"Error importing JSON: {e}")
            return 0


def scan_barcode() -> Optional[str]:
    """Scan a barcode using camera and return the decoded data."""
    try:
        import cv2
        from pyzbar.pyzbar import decode
        
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            raise Exception("Camera not available")
        
        print("Position barcode in front of camera. Press 'q' to quit scanning.")
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            decoded_objects = decode(frame)
            for obj in decoded_objects:
                barcode_data = obj.data.decode('utf-8')
                cap.release()
                cv2.destroyAllWindows()
                return barcode_data
            
            cv2.imshow('Barcode Scanner', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        cap.release()
        cv2.destroyAllWindows()
        return None
    except Exception as e:
        # Non-interactive backend: do not prompt for terminal input.
        print(f"Camera not available ({e}).")
        return None


class Warehouse:
    """Main warehouse management system."""
    
    def __init__(self, name: str, capacity: int):
        self.name = name
        self.capacity = capacity
        self.items_file = _DATA_DIR / "inventory_items.json"
        self.shipments_file = _DATA_DIR / "shipments.json"
        self.movements_file = _DATA_DIR / "stock_movements.json"
        self.items: Dict[str, Item] = {}
        self.shipments: Dict[str, Shipment] = {}
        self.barcode_map: Dict[str, str] = {}
        self.po_db = PurchaseOrderDatabase()
        self.stock_movements: List[StockMovement] = []
        self.user_manager = UserManager()
        self.load_items()
        self.load_movements()
        self.load_shipments()
        self._build_barcode_map()
    
    def load_items(self) -> None:
        """Load inventory items from JSON file."""
        if self.items_file.exists():
            try:
                with open(self.items_file, 'r') as f:
                    data = json.load(f)
                    self.items = {item_id: Item(**item_data) for item_id, item_data in data.items()}
                print(f"Loaded {len(self.items)} inventory items.")
            except Exception as e:
                print(f"Error loading inventory items: {e}")
    
    def save_items(self) -> None:
        """Save inventory items to JSON file."""
        try:
            data = {item_id: item.__dict__ for item_id, item in self.items.items()}
            with open(self.items_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving inventory items: {e}")
    
    def load_movements(self) -> None:
        """Load stock movements from JSON file."""
        if self.movements_file.exists():
            try:
                with open(self.movements_file, 'r') as f:
                    data = json.load(f)
                    self.stock_movements = [StockMovement(**movement) for movement in data]
                print(f"Loaded {len(self.stock_movements)} stock movements.")
            except Exception as e:
                print(f"Error loading stock movements: {e}")

    def save_movements(self) -> None:
        """Save stock movements to JSON file."""
        try:
            data = [movement.__dict__ for movement in self.stock_movements]
            with open(self.movements_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving stock movements: {e}")

    def load_shipments(self) -> None:
        """Load shipments from JSON file."""
        if not self.shipments_file.exists():
            return
        try:
            with open(self.shipments_file, 'r') as f:
                data = json.load(f)
            for sid, s in data.items():
                arrival_raw = s.get('arrival_time')
                self.shipments[sid] = Shipment(
                    shipment_id=s['shipment_id'],
                    po_number=s.get('po_number'),
                    invoice_number=s.get('invoice_number'),
                    expected_items=s.get('expected_items', {}),
                    arrival_time=datetime.fromisoformat(arrival_raw) if arrival_raw else None,
                    scanned_items=s.get('scanned_items', {}),
                    unexpected_items=s.get('unexpected_items', {}),
                    status=s.get('status', 'pending'),
                )
            print(f"Loaded {len(self.shipments)} shipments.")
        except Exception as e:
            print(f"Error loading shipments: {e}")

    def _build_barcode_map(self) -> None:
        """Build vendor barcode to internal SKU lookup from current PO data."""
        self.barcode_map = {}
        for po in self.po_db.list_pos():
            for sku, po_item in po.items.items():
                vendor_code = (po_item.item_code or "").strip().upper()
                if vendor_code and vendor_code != sku.upper():
                    self.barcode_map[vendor_code] = sku

    def save_shipments(self) -> None:
        """Save shipments to JSON file."""
        try:
            data = {}
            for sid, shipment in self.shipments.items():
                data[sid] = {
                    'shipment_id': shipment.shipment_id,
                    'po_number': shipment.po_number,
                    'invoice_number': shipment.invoice_number,
                    'expected_items': shipment.expected_items,
                    'arrival_time': shipment.arrival_time.isoformat() if shipment.arrival_time else None,
                    'scanned_items': shipment.scanned_items,
                    'unexpected_items': shipment.unexpected_items,
                    'status': shipment.status,
                }
            with open(self.shipments_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving shipments: {e}")
    
    def record_movement(self, item_id: str, previous_qty: int, new_qty: int, reason: str, source: str = "", user_note: str = "") -> None:
        """Record a stock movement for audit trail."""
        movement = StockMovement(
            item_id=item_id,
            previous_quantity=previous_qty,
            new_quantity=new_qty,
            change_amount=new_qty - previous_qty,
            reason=reason,
            source=source,
            user_id=self.user_manager.get_current_user_id(),
            user_note=user_note
        )
        self.stock_movements.append(movement)
        self.save_movements()

    def receive_inventory(self, sku: str, qty: int, source: str, note: str = "") -> None:
        """Add received quantity to inventory, creating a placeholder item if needed."""
        if qty <= 0:
            return

        item = self.get_item(sku)
        if item:
            previous_qty = item.quantity
            item.quantity += qty
        else:
            previous_qty = 0
            item = Item(item_id=sku, name="Unknown Item", quantity=qty, location="Unassigned")
            self.items[sku] = item

        self.save_items()
        self.record_movement(sku, previous_qty, item.quantity, "shipment_checkin", source, note)

    def add_item(self, item: Item) -> bool:
        """Add an item to the warehouse."""
        if item.item_id in self.items:
            self.items[item.item_id].quantity += item.quantity
        else:
            self.items[item.item_id] = item
        self.save_items()
        return True
    
    def remove_item(self, item_id: str, quantity: int) -> bool:
        """Remove quantity of an item from warehouse."""
        if item_id not in self.items:
            return False
        if self.items[item_id].quantity < quantity:
            return False
        self.items[item_id].quantity -= quantity
        if self.items[item_id].quantity == 0:
            del self.items[item_id]
        self.save_items()
        return True

    def delete_item(self, item_id: str) -> bool:
        """Delete an item from inventory entirely."""
        if item_id not in self.items:
            return False
        del self.items[item_id]
        self.save_items()
        return True

    def update_item_details(self, item_id: str, name: Optional[str] = None, location: Optional[str] = None) -> bool:
        """Update non-quantity fields for an inventory item."""
        item = self.get_item(item_id)
        if not item:
            return False

        if name is not None:
            name = name.strip()
            if not name:
                return False
            item.name = name

        if location is not None:
            location = location.strip()
            if not location:
                return False
            item.location = location

        self.save_items()
        return True
    
    def update_item_quantity(self, item_id: str, new_quantity: int, reason: str, source: str = "", user_note: str = "") -> bool:
        """Update the quantity of an item and save the inventory change."""
        item = self.get_item(item_id)
        if not item:
            return False
        previous_qty = item.quantity
        item.quantity = new_quantity
        self.record_movement(item_id, previous_qty, new_quantity, reason, source, user_note)
        self.save_items()
        return True
    
    def get_item(self, item_id: str) -> Optional[Item]:
        """Retrieve an item by ID."""
        return self.items.get(item_id)
    
    def list_items(self) -> List[Item]:
        """List all items in warehouse."""
        return list(self.items.values())
    
    def get_inventory_value(self) -> float:
        """Calculate total inventory value (using PO pricing data).
        
        Note: Inventory items no longer store pricing. For accurate valuation,
        query PO data separately by linking SKU to POs."""
        return 0.0  # Placeholder - pricing is now in POItem (POs), not Item
    
    def list_shipments(self) -> List[Shipment]:
        """List all shipments."""
        return list(self.shipments.values())
    
    def add_shipment(self, shipment: Shipment) -> bool:
        """Add a shipment to the warehouse."""
        if shipment.shipment_id in self.shipments:
            return False  # Shipment already exists
        self.shipments[shipment.shipment_id] = shipment
        self.save_shipments()
        return True

    def export_shipments(self, file_path: str) -> bool:
        """Export shipment data to Excel (.xlsx) or CSV (.csv)."""
        path = Path(file_path)
        rows = []
        for shipment in self.list_shipments():
            po_source = ''
            if shipment.po_number:
                po = self.po_db.get_po(shipment.po_number)
                po_source = po.source_file if po else ''

            # Spreadsheet-friendly export: one row per SKU instead of JSON blobs.
            sku_keys = sorted(set(shipment.expected_items.keys()) | set(shipment.scanned_items.keys()))
            if not sku_keys:
                sku_keys = [""]

            for sku in sku_keys:
                rows.append({
                    'shipment_id': shipment.shipment_id,
                    'po_number': shipment.po_number or '',
                    'po_source_file': po_source,
                    'invoice_number': shipment.invoice_number or '',
                    'arrival_time': shipment.arrival_time.isoformat() if shipment.arrival_time else '',
                    'status': shipment.status,
                    'sku': sku,
                    'expected_quantity': shipment.expected_items.get(sku, 0) if sku else 0,
                    'scanned_quantity': shipment.scanned_items.get(sku, 0) if sku else 0,
                })

        if path.suffix.lower() == '.csv':
            try:
                with open(path, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=rows[0].keys() if rows else [
                        'shipment_id', 'po_number', 'po_source_file', 'invoice_number', 'arrival_time', 'status', 'sku', 'expected_quantity', 'scanned_quantity'
                    ])
                    writer.writeheader()
                    writer.writerows(rows)
                return True
            except Exception as e:
                print(f"Error exporting shipments to CSV: {e}")
                return False

        if path.suffix.lower() in {'.xlsx', '.xls'}:
            try:
                from openpyxl import Workbook
            except ImportError:
                print("openpyxl not installed. Install it to export to .xlsx, or export to .csv instead.")
                return False

            try:
                workbook = Workbook()
                sheet = workbook.active
                sheet.title = 'Shipments'
                headers = [
                    'shipment_id', 'po_number', 'po_source_file', 'invoice_number',
                    'arrival_time', 'status', 'sku', 'expected_quantity', 'scanned_quantity'
                ]
                sheet.append(headers)
                for row in rows:
                    sheet.append([row[h] for h in headers])
                workbook.save(path)
                return True
            except Exception as e:
                print(f"Error exporting shipments to Excel: {e}")
                return False

        print("Unsupported file type. Use .csv or .xlsx.")
        return False
    
    def create_shipment_from_po(self, po_number: str) -> Optional[Shipment]:
        """Create a shipment from a PO, auto-populating expected items.
        
        Uses PO# as shipment ID if unique, otherwise auto-generates ID.
        """
        po = self.po_db.get_po(po_number)
        if not po:
            print(f"PO {po_number} not found.")
            return None
        
        # Convert PO items to expected quantities (use remaining expected minus received quantities)
        expected_items = {}
        for sku, po_item in po.items.items():
            remaining = max(po_item.expected_quantity - po_item.received_quantity, 0)
            if remaining > 0:
                expected_items[sku] = remaining
        
        # Determine shipment ID: use PO# if unique, otherwise auto-generate
        if po_number not in self.shipments:
            ship_id = po_number  # Use PO# as shipment ID if unique
        else:
            ship_id = f"SHIP-{po_number}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        shipment = Shipment(
            shipment_id=ship_id,
            po_number=po_number,
            expected_items=expected_items
        )
        self.add_shipment(shipment)
        return shipment
    
    def check_in_shipment_by_po(
        self,
        po_number: str,
        use_scanning: bool = True,
        manual_entries: Optional[Dict[str, int]] = None,
        confirm_unexpected: Optional[Callable[[str, int], bool]] = None,
        verbose: bool = True
    ) -> Dict[str, str]:
        """Check in a shipment using PO number, auto-creating shipment if needed."""
        # Look for existing shipment or create one from PO
        shipment = None
        for ship in self.shipments.values():
            if ship.po_number == po_number and ship.status in ("pending", "in_progress"):
                shipment = ship
                break
        
        if not shipment:
            shipment = self.create_shipment_from_po(po_number)
            if not shipment:
                return {"error": f"Cannot create shipment from PO {po_number}"}

        po = self.po_db.get_po(po_number)
        if po and verbose:
            print(f"Loaded PO {po_number} - status: {po.status}")
            print("Expected SKUs and remaining quantities:")
            for sku, po_item in po.items.items():
                remaining = max(po_item.expected_quantity - po_item.received_quantity, 0)
                print(f"  {sku}: expected {po_item.expected_quantity}, received {po_item.received_quantity}, remaining {remaining}")
            print()
        
        return self.check_in_shipment(
            shipment.shipment_id,
            use_scanning,
            manual_entries=manual_entries,
            confirm_unexpected=confirm_unexpected,
            verbose=verbose
        )
    
    def check_in_shipment(
        self,
        shipment_id: str,
        use_scanning: bool = True,
        manual_entries: Optional[Dict[str, int]] = None,
        confirm_unexpected: Optional[Callable[[str, int], bool]] = None,
        verbose: bool = True
    ) -> Dict[str, str]:
        """Collect scanned items then save and finalize the shipment check-in."""
        if shipment_id not in self.shipments:
            return {"error": "Shipment not found"}

        shipment = self.shipments[shipment_id]
        # Start from any entries already saved (supports resuming an in-progress check-in)
        scanned = dict(shipment.scanned_items)

        if verbose:
            print(f"Starting check-in for shipment {shipment_id}")

        if use_scanning:
            if verbose:
                print("Scan barcodes. Press 'q' in camera window when done scanning all items.")
            while True:
                sku = scan_barcode()
                if sku is None:
                    break
                scanned[sku] = scanned.get(sku, 0) + 1
                if verbose:
                    print(f"Scanned: {sku}, current count: {scanned[sku]}")
        elif manual_entries is not None:
            scanned = dict(manual_entries)
            if verbose:
                print(f"Manual check-in entries: {scanned}")
        else:
            if verbose:
                print("Manual entry mode requires `manual_entries` in non-interactive backend mode.")
            return {
                "error": "manual_entries required when use_scanning is False in non-interactive backend mode"
            }

        self.save_partial_checkin(shipment_id, scanned)
        return self.finalize_checkin(shipment_id, confirm_unexpected=confirm_unexpected, verbose=verbose)

    def save_partial_checkin(self, shipment_id: str, scanned: Dict[str, int]) -> bool:
        """Save partial check-in progress to a shipment without processing inventory or PO updates."""
        shipment = self.shipments.get(shipment_id)
        if not shipment:
            return False
        shipment.scanned_items = dict(scanned)
        if shipment.status in ("pending", "in_progress"):
            shipment.status = "in_progress"
        self.save_shipments()
        return True

    def finalize_checkin(
        self,
        shipment_id: str,
        confirm_unexpected: Optional[Callable[[str, int], bool]] = None,
        verbose: bool = True
    ) -> Dict[str, str]:
        """Process the scanned_items already saved on a shipment, update inventory and PO, and set final status."""
        shipment = self.shipments.get(shipment_id)
        if not shipment:
            return {"error": "Shipment not found"}

        shipment.arrival_time = datetime.now()
        shipment.unexpected_items = {}
        scanned = shipment.scanned_items

        discrepancies = {}
        po = self.po_db.get_po(shipment.po_number) if shipment.po_number else None

        for sku, qty in scanned.items():
            po_item = po.items.get(sku) if po else None
            if po_item:
                # Expected SKU — receive it
                self.po_db.receive_po_item(po.po_number, sku, qty)
                self.receive_inventory(sku, qty, shipment.shipment_id, f"Received {qty} units from shipment {shipment.shipment_id}")
            else:
                # Unexpected SKU — ask for confirmation
                if shipment.po_number:
                    if confirm_unexpected is not None:
                        accept = confirm_unexpected(sku, qty)
                    else:
                        # Non-interactive backend default: reject unexpected items
                        # unless caller provides an explicit confirmation callback.
                        accept = False
                        if verbose:
                            print(f"\n⚠️  UNUSUAL ITEM: {sku} x{qty}")
                            print(f"This SKU is NOT on PO {shipment.po_number}")
                            print("No confirm callback provided; defaulting to reject.")

                    if accept:
                        self.receive_inventory(sku, qty, shipment.shipment_id, f"Received unexpected SKU {sku} from shipment {shipment.shipment_id}")
                        if verbose:
                            print(f"✓ {sku} accepted and added to inventory.")
                    else:
                        shipment.unexpected_items[sku] = qty
                        if verbose:
                            print(f"✗ {sku} rejected - NOT added to inventory.")
                else:
                    # No PO linked — just receive it
                    self.receive_inventory(sku, qty, shipment.shipment_id, f"Received item {sku} (no PO) from shipment {shipment.shipment_id}")

        for sku, expected in shipment.expected_items.items():
            actual = scanned.get(sku, 0)
            if actual != expected:
                discrepancies[sku] = f"Expected {expected}, scanned {actual}"

        if shipment.unexpected_items:
            discrepancies.update({sku: f"Unexpected item scanned ({qty})" for sku, qty in shipment.unexpected_items.items()})

        if discrepancies:
            shipment.status = "discrepancies"
            if verbose:
                print("\n" + "=" * 60)
                print("⚠️  DISCREPANCIES FOUND")
                print("=" * 60)
                for sku, msg in discrepancies.items():
                    print(f"  {sku}: {msg}")
                print("=" * 60)
        else:
            shipment.status = "checked_in"
            if verbose:
                print("\n✓ Check-in successful, no discrepancies.")

        self.save_shipments()
        return discrepancies


# GUI-first architecture: this module intentionally exposes backend classes only.
