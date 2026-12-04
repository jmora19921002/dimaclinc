
from app import app, db
# Import models from app, assuming they are defined there
from app import Proveedor, ServicioClinico

def create_tables():
    with app.app_context():
        print("Creating missing tables...")
        try:
            db.create_all()
            print("Successfully created tables.")
            
            # Verify tables exist
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            tables = inspector.get_table_names()
            print(f"Current tables: {tables}")
            
            if 'proveedor' in tables: # SQLAlchemy default is singular if not specified, or plural if specified.
                 print("Confirmed: 'proveedor' table exists.")
            elif 'proveedores' in tables:
                 print("Confirmed: 'proveedores' table exists.")
            else:
                 print("WARNING: 'proveedor'/'proveedores' table NOT found after creation.")

        except Exception as e:
            print(f"Error creating tables: {e}")

if __name__ == "__main__":
    create_tables()
