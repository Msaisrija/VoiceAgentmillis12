# import os
# from dotenv import load_dotenv
# import pymysql
# from pymysql import cursors
# from typing import Dict, List, Optional, Any, Tuple
# import json
# from openai import OpenAI
# import sqlparse
# from sqlparse.sql import IdentifierList, Identifier, Where
# from sqlparse.tokens import Keyword, DML
# from fastapi import FastAPI
# from pydantic import BaseModel
# import uvicorn
# import datetime
# import decimal
# import re


# def serialize_result(obj):
#     """Serialize database results for JSON compatibility"""
#     if isinstance(obj, decimal.Decimal):
#         return float(obj)
#     if isinstance(obj, (datetime.date, datetime.datetime)):
#         return obj.isoformat()
#     return obj


# def normalize_phone_variants(phone: Optional[str]) -> Tuple[List[str], Optional[str]]:
#     """
#     Generate phone number candidates for matching and return preferred normalized value.
#     - Returns (candidates, normalized_local)
#     """
#     if not phone:
#         return [], None

#     digits_only = re.sub(r"\D", "", phone)
#     candidates: List[str] = []

#     if phone:
#         candidates.append(phone)
#     if digits_only:
#         candidates.append(digits_only)
#         candidates.append(f"+{digits_only}")
#         if len(digits_only) > 10:
#             local_digits = digits_only[-10:]
#             candidates.append(local_digits)
#             candidates.append(f"+{local_digits}")
#         else:
#             local_digits = digits_only
#     else:
#         local_digits = None

#     # Deduplicate while preserving order
#     seen = set()
#     unique_candidates: List[str] = []
#     for candidate in candidates:
#         if candidate and candidate not in seen:
#             unique_candidates.append(candidate)
#             seen.add(candidate)

#     return unique_candidates, local_digits


# load_dotenv()


# # ============================================================================
# # 1. DATABASE CONFIGURATION
# # ============================================================================

# class DatabaseConfig:
#     def __init__(self):
#         self.db_host = os.getenv('DB_HOST')
#         self.db_port = os.getenv('DB_PORT', '3306')
#         self.db_name = os.getenv('DB_NAME')
#         self.db_user = os.getenv('DB_USER')
#         self.db_password = os.getenv('DB_PASSWORD')
#         self.openai_api_key = os.getenv('OPENAI_API_KEY')
#         self._validate()
        
#         print("\n" + "="*80)
#         print("DATABASE CONFIGURATION")
#         print("="*80)
#         print(f"Host: {self.db_host}:{self.db_port}")
#         print(f"Database: {self.db_name}")
#         print(f"User: {self.db_user}")
#         print(f"OpenAI API Key: {'*' * 20}{self.openai_api_key[-4:] if self.openai_api_key else 'NOT SET'}")
#         print("="*80 + "\n")
    
#     def _validate(self):
#         required = {
#             'DB_HOST': self.db_host,
#             'DB_NAME': self.db_name,
#             'DB_USER': self.db_user,
#             'DB_PASSWORD': self.db_password,
#             'OPENAI_API_KEY': self.openai_api_key
#         }
#         missing = [k for k, v in required.items() if not v]
#         if missing:
#             raise ValueError(f"Missing required environment variables: {', '.join(missing)}")


# # ============================================================================
# # 2. DATABASE CONNECTION
# # ============================================================================

# class DatabaseConnection:
#     def __init__(self, config: DatabaseConfig):
#         self.config = config
#         self.connection = None
        
#     def connect(self):
#         print("\n[CONNECTION] Attempting to connect to MySQL...")
#         try:
#             self.connection = pymysql.connect(
#                 host=self.config.db_host,
#                 port=int(self.config.db_port),
#                 user=self.config.db_user,
#                 password=self.config.db_password,
#                 database=self.config.db_name,
#                 charset='utf8mb4',
#                 cursorclass=cursors.DictCursor,
#                 ssl=None,
#                 autocommit=False  # Changed to False for transaction support
#             )
#             print(f"[CONNECTION] ✅ Successfully connected to MySQL database: {self.config.db_name}")
#             return True
#         except Exception as e:
#             print(f"[CONNECTION] ❌ Connection failed: {e}")
#             return False
    
#     def ensure_connection(self):
#         try:
#             if not self.connection or not self.connection.open:
#                 print("[CONNECTION] Connection closed, reconnecting...")
#                 return self.connect()
#             self.connection.ping(reconnect=True)
#             return True
#         except:
#             print("[CONNECTION] Ping failed, reconnecting...")
#             return self.connect()
    
#     def execute_query(self, query: str, params: tuple = None, is_write: bool = False):
#         """Execute query with transaction support for writes"""
#         print("\n" + "="*80)
#         print("EXECUTING QUERY")
#         print("="*80)
#         print(f"Query Type: {'WRITE (DML)' if is_write else 'READ'}")
#         print(f"SQL: {query}")
#         if params:
#             print(f"Parameters: {params}")
#         print("="*80)
        
#         self.ensure_connection()
        
#         try:
#             with self.connection.cursor() as cursor:
#                 cursor.execute(query, params)
                
#                 if is_write:
#                     # For write operations, commit and return affected rows
#                     self.connection.commit()
#                     rows_affected = cursor.rowcount
#                     print(f"[EXECUTE] ✅ Write operation successful")
#                     print(f"[EXECUTE] Rows affected: {rows_affected}")
#                     print("="*80 + "\n")
#                     return {"success": True, "rows_affected": rows_affected}
#                 else:
#                     # For read operations, fetch results
#                     results = cursor.fetchall()
#                     print(f"[EXECUTE] ✅ Query executed successfully")
#                     print(f"[EXECUTE] Rows returned: {len(results)}")
#                     if results:
#                         print(f"[EXECUTE] Sample result: {results[0] if len(results) > 0 else 'N/A'}")
#                     print("="*80 + "\n")
#                     return results
                    
#         except Exception as e:
#             if is_write:
#                 self.connection.rollback()
#                 print(f"[EXECUTE] ❌ Write operation failed, rolled back")
#             print(f"[EXECUTE] ❌ Error: {str(e)}")
#             print("="*80 + "\n")
#             raise


# # ============================================================================
# # 3. SCHEMA DISCOVERY
# # ============================================================================

# class SchemaDiscovery:
#     def __init__(self, db_connection: DatabaseConnection):
#         self.db = db_connection
#         self.schema_cache = {}
        
#     def discover_all_tables(self) -> List[str]:
#         """Get all table names"""
#         print("\n[SCHEMA] Discovering all tables...")
#         query = """
#             SELECT TABLE_NAME 
#             FROM INFORMATION_SCHEMA.TABLES 
#             WHERE TABLE_SCHEMA = DATABASE()
#             AND TABLE_TYPE = 'BASE TABLE'
#         """
#         tables = self.db.execute_query(query)
#         table_names = [t['TABLE_NAME'] for t in tables]
#         print(f"[SCHEMA] 📊 Discovered {len(table_names)} tables: {table_names}")
#         return table_names
    
#     def discover_columns(self, table_name: str) -> List[Dict]:
#         """Get all columns for a table"""
#         print(f"[SCHEMA] Discovering columns for table: {table_name}")
#         query = """
#             SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT
#             FROM INFORMATION_SCHEMA.COLUMNS
#             WHERE TABLE_SCHEMA = DATABASE()
#             AND TABLE_NAME = %s
#             ORDER BY ORDINAL_POSITION
#         """
#         columns = self.db.execute_query(query, (table_name,))
#         # print(f"[SCHEMA]   Found {len(columns)} columns: {[c['COLUMN_NAME'] for c in columns]}")
#         return columns
    
#     def discover_foreign_keys(self) -> List[Dict]:
#         """Get foreign key relationships"""
#         print("\n[SCHEMA] Discovering foreign key relationships...")
#         query = """
#             SELECT 
#                 TABLE_NAME,
#                 COLUMN_NAME,
#                 REFERENCED_TABLE_NAME,
#                 REFERENCED_COLUMN_NAME
#             FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
#             WHERE TABLE_SCHEMA = DATABASE()
#             AND REFERENCED_TABLE_NAME IS NOT NULL
#         """
#         fks = self.db.execute_query(query)
#         # print(f"[SCHEMA] Found {len(fks)} foreign key relationships")
#         for fk in fks:
#             print(f"[SCHEMA]   {fk['TABLE_NAME']}.{fk['COLUMN_NAME']} → {fk['REFERENCED_TABLE_NAME']}.{fk['REFERENCED_COLUMN_NAME']}")
#         return fks
    
#     def build_full_schema(self) -> Dict:
#         """Build complete schema metadata"""
#         print("\n" + "="*80)
#         print("BUILDING FULL SCHEMA")
#         print("="*80)
        
#         tables = self.discover_all_tables()
#         schema = {}
        
#         for table in tables:
#             columns = self.discover_columns(table)
#             schema[table] = {
#                 'columns': [c['COLUMN_NAME'] for c in columns],
#                 'column_details': columns
#             }
        
#         fks = self.discover_foreign_keys()
        
#         for fk in fks:
#             table = fk['TABLE_NAME']
#             if table in schema:
#                 if 'foreign_keys' not in schema[table]:
#                     schema[table]['foreign_keys'] = []
#                 schema[table]['foreign_keys'].append({
#                     'column': fk['COLUMN_NAME'],
#                     'references': f"{fk['REFERENCED_TABLE_NAME']}.{fk['REFERENCED_COLUMN_NAME']}"
#                 })
        
#         self.schema_cache = schema
        
#         print("\n[SCHEMA] ✅ Schema discovery complete!")
#         print("[SCHEMA] Schema Summary:")
#         for table, info in schema.items():
#             print(f"[SCHEMA]   Table: {table}")
#             print(f"[SCHEMA]     Columns: {', '.join(info['columns'])}")
#             if 'foreign_keys' in info:
#                 for fk in info['foreign_keys']:
#                     print(f"[SCHEMA]     FK: {fk['column']} → {fk['references']}")
#         print("="*80 + "\n")
        
#         return schema
    
#     def find_user_tables(self) -> Dict[str, str]:
#         """Find tables with user-related columns"""
#         print("\n[SCHEMA] Finding user-related tables...")
#         user_columns = ['user_id', 'userid', 'customer_id', 'customerid', 'user_name', 'username']
#         user_tables = {}
        
#         for table, info in self.schema_cache.items():
#             for col in info['columns']:
#                 if col.lower() in user_columns:
#                     user_tables[table] = col
#                     break
        
#         print(f"[SCHEMA] 👤 User-related tables: {user_tables}")
#         return user_tables


# # ============================================================================
# # 4. USER VALIDATION
# # ============================================================================

# class UserValidator:
#     def __init__(self, db_connection: DatabaseConnection, schema: SchemaDiscovery):
#         self.db = db_connection
#         self.schema = schema
#         self.validated_user = None
    
#     def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
#         """Validate user by ID, name, phone, or other identifier - dynamically checks ALL tables"""
#         print("\n" + "="*80)
#         print("USER VALIDATION")
#         print("="*80)
#         print(f"Identifier Type: {identifier_type}")
#         print(f"Identifier Value: {identifier_value}")
        
#         # Get ALL tables from schema - NO HARDCODING
#         all_tables = list(self.schema.schema_cache.keys())
#         print(f"[VALIDATION] Searching ALL tables in schema: {all_tables}")
        
#         # Define column patterns for each identifier type - these are patterns, not hardcoded names
#         identifier_patterns = {
#             'phone': ['phone', 'mobile', 'contact', 'telephone', 'cell', 'tel'],
#             'phone_number': ['phone', 'mobile', 'contact', 'telephone', 'cell', 'tel'],
#             'mobile': ['phone', 'mobile', 'contact', 'telephone', 'cell', 'tel'],
#             'id': ['id'],
#             'user_id': ['id', 'user_id', 'customer_id', 'patient_id', 'account_id'],
#             'name': ['name', 'full_name', 'username', 'customer_name', 'patient_name'],
#             'username': ['name', 'full_name', 'username', 'customer_name', 'patient_name'],
#             'email': ['email', 'email_address', 'customer_email', 'patient_email']
#         }
        
#         # Get patterns for this identifier type
#         identifier_lower = identifier_type.lower()
#         patterns = identifier_patterns.get(identifier_lower, [identifier_lower])
        
#         # Search through ALL tables
#         for table in all_tables:
#             if table not in self.schema.schema_cache:
#                 continue
                
#             columns = self.schema.schema_cache[table]['columns']
#             print(f"\n[VALIDATION] Checking table: {table}")
#             print(f"[VALIDATION] Available columns: {columns}")
            
#             # Find matching columns based on patterns
#             matching_columns = []
#             for pattern in patterns:
#                 for col in columns:
#                     if pattern in col.lower() and col not in matching_columns:
#                         matching_columns.append(col)
            
#             # If no pattern match found, try all columns (for phone numbers especially)
#             if not matching_columns and identifier_lower in ['phone', 'phone_number', 'mobile']:
#                 print(f"[VALIDATION] No pattern match found, trying all columns for phone number...")
#                 matching_columns = columns  # Try all columns
            
#             # Try each matching column
#             for col in matching_columns:
#                 print(f"[VALIDATION] Trying column: {col}")
                
#                 try:
#                     # Prepare query
#                     query = f"SELECT * FROM {table} WHERE {col} = %s LIMIT 1"
#                     print(f"[VALIDATION] Query: {query}")
                    
#                     # Prepare candidate values (especially for phone numbers)
#                     if identifier_lower in ['phone', 'phone_number', 'mobile']:
#                         candidates, normalized_input = normalize_phone_variants(identifier_value)
#                         if not candidates:
#                             candidates = [identifier_value]
#                     else:
#                         candidates = [identifier_value]
#                         normalized_input = None
                    
#                     # Try each candidate value
#                     for candidate in candidates:
#                         print(f"[VALIDATION] Trying value: {candidate}")
#                         try:
#                             result = self.db.execute_query(query, (candidate,))
                            
#                             if result and len(result) > 0:
#                                 # Dynamically extract ID field - try common ID column names
#                                 record = result[0]
#                                 record_id = None
                                
#                                 # Try to find any ID column in the record
#                                 for id_field in ['id', 'user_id', 'customer_id', 'patient_id', 'account_id', 
#                                                 f'{table.split("_")[0]}_id' if '_' in table else f'{table}_id']:
#                                     if id_field in record and record[id_field] is not None:
#                                         record_id = record[id_field]
#                                         break
                                
#                                 # If no ID found, use the first column value or None
#                                 if record_id is None and record:
#                                     # Try to use the first column as ID
#                                     first_col = list(record.keys())[0] if record else None
#                                     if first_col:
#                                         record_id = record.get(first_col)
                                
#                                 stored_value = record.get(col)
#                                 _, normalized_stored = normalize_phone_variants(stored_value) if stored_value else ([], None)
                                
#                                 self.validated_user = {
#                                     'user_id': record_id,  # Can be any ID (user_id, patient_id, etc.)
#                                     'table': table,
#                                     'data': record,
#                                     'matched_column': col,
#                                     'identifier_type': identifier_type,
#                                     'identifier_value': identifier_value
#                                 }
                                
#                                 if normalized_stored:
#                                     self.validated_user['normalized_phone'] = normalized_stored
#                                 elif normalized_input:
#                                     self.validated_user['normalized_phone'] = normalized_input
                                
#                                 print(f"\n[VALIDATION] ✅ Record validated successfully!")
#                                 print(f"[VALIDATION] Record ID: {record_id}")
#                                 print(f"[VALIDATION] Table: {table}")
#                                 print(f"[VALIDATION] Matched Column: {col}")
#                                 print(f"[VALIDATION] Record Data: {json.dumps({k: serialize_result(v) for k, v in record.items()}, indent=2)}")
#                                 if self.validated_user.get('normalized_phone'):
#                                     print(f"[VALIDATION] Normalized Phone: {self.validated_user['normalized_phone']}")
#                                 print("="*80 + "\n")
#                                 return self.validated_user
#                         except Exception as e:
#                             print(f"[VALIDATION] Error querying {table}.{col} with value {candidate}: {str(e)}")
#                             continue
                            
#                 except Exception as e:
#                     print(f"[VALIDATION] Error preparing query for {table}.{col}: {str(e)}")
#                     continue
        
#         # If we get here, no match was found in any table
#         print(f"\n[VALIDATION] ❌ Record not found in any table")
#         print(f"[VALIDATION] Attempted to match: {identifier_type} = {identifier_value}")
#         print(f"[VALIDATION] Searched ALL tables: {all_tables}")
#         print(f"[VALIDATION] Used patterns: {patterns}")
#         print(f"[VALIDATION] Please check:")
#         print(f"  1. Column name in database (might be different from expected patterns)")
#         print(f"  2. Value format in database (might need normalization)")
#         print(f"  3. Whether the value exists in any table in the database")
#         print("="*80 + "\n")
#         return None
    
#     def is_validated(self) -> bool:
#         return self.validated_user is not None


# # ============================================================================
# # 5. SQL QUERY VALIDATOR
# # ============================================================================

# class SQLValidator:
#     def __init__(self, schema: SchemaDiscovery):
#         self.schema = schema
#         # Only block truly dangerous operations
#         self.blocked_keywords = ['DROP', 'TRUNCATE', 'ALTER', 'GRANT', 'REVOKE', 'CREATE DATABASE', 'DROP DATABASE']
        
#     def validate_query(self, sql: str, validated_user: Dict = None) -> tuple[bool, str]:
#         """Validate SQL query for safety - dynamically checks for ID filter based on validated_user"""
#         print("\n" + "="*80)
#         print("SQL VALIDATION")
#         print("="*80)
#         print(f"SQL: {sql}")
        
#         # Extract ID field information from validated_user dynamically
#         record_id = None
#         id_field_names = []
        
#         if validated_user:
#             record_id = validated_user.get('user_id')
#             record_data = validated_user.get('data', {})
#             record_table = validated_user.get('table')
            
#             # Find all possible ID field names from the record
#             for field_name in ['user_id', 'patient_id', 'customer_id', 'account_id', 'id']:
#                 if field_name in record_data and record_data[field_name] is not None:
#                     id_field_names.append(field_name)
            
#             # Also try to derive ID field from table name
#             if record_table:
#                 if '_' in record_table:
#                     derived_id = f"{record_table.split('_')[0]}_id"
#                     if derived_id not in id_field_names:
#                         id_field_names.append(derived_id)
#                 else:
#                     derived_id = f"{record_table}_id"
#                     if derived_id not in id_field_names:
#                         id_field_names.append(derived_id)
            
#             print(f"[VALIDATION] Record ID: {record_id}")
#             print(f"[VALIDATION] ID Field Names to check: {id_field_names}")
#         else:
#             print(f"[VALIDATION] No validated user - skipping ID filter validation")
        
#         sql_upper = sql.upper()
        
#         # Check for blocked keywords
#         for keyword in self.blocked_keywords:
#             if keyword in sql_upper:
#                 error = f"❌ Blocked keyword: {keyword}"
#                 print(f"[VALIDATION] {error}")
#                 print("="*80 + "\n")
#                 return False, error
        
#         # Determine query type
#         is_select = sql_upper.strip().startswith('SELECT')
#         is_update = sql_upper.strip().startswith('UPDATE')
#         is_insert = sql_upper.strip().startswith('INSERT')
#         is_delete = sql_upper.strip().startswith('DELETE')
        
#         query_type = "UNKNOWN"
#         if is_select:
#             query_type = "SELECT"
#         elif is_update:
#             query_type = "UPDATE"
#         elif is_insert:
#             query_type = "INSERT"
#         elif is_delete:
#             query_type = "DELETE"
        
#         print(f"[VALIDATION] Query Type: {query_type}")
        
#         # Parse SQL to extract tables
#         try:
#             parsed = sqlparse.parse(sql)[0]
#             tables = self._extract_tables(parsed)
#             print(f"[VALIDATION] Tables involved: {tables}")
            
#             # Validate tables exist
#             for table in tables:
#                 if table not in self.schema.schema_cache:
#                     error = f"❌ Unknown table: {table}"
#                     print(f"[VALIDATION] {error}")
#                     print("="*80 + "\n")
#                     return False, error
#         except Exception as e:
#             print(f"[VALIDATION] Warning: Could not parse SQL: {str(e)}")
        
#         # For UPDATE and DELETE, check if ID filter is needed
#         # Only require ID filter for personal data queries, not general queries
#         if (is_update or is_delete) and validated_user and record_id and id_field_names:
#             # Check if any ID field filter exists
#             has_id_filter = False
#             for id_field in id_field_names:
#                 if self._has_id_filter(sql, id_field, record_id):
#                     has_id_filter = True
#                     print(f"[VALIDATION] ✅ Found {id_field} filter")
#                     break
            
#             # Only require ID filter if this appears to be a personal data query
#             # General queries (like updating diagnosis codes) don't need user ID filter
#             sql_lower = sql.lower()
#             # Heuristic: if query has WHERE clause but no ID filter for personal data, warn but don't block
#             # This allows general queries to proceed
#             if not has_id_filter:
#                 print(f"[VALIDATION] ⚠️  No ID filter found - query may affect multiple records")
#                 # Don't block - allow general queries to proceed
#                 # Only block if it's clearly a personal data query
        
#         print(f"[VALIDATION] ✅ Query validated successfully")
#         print("="*80 + "\n")
#         return True, "✅ Query validated"
    
#     def _extract_tables(self, parsed) -> List[str]:
#         """Extract table names from parsed SQL"""
#         tables = []
#         from_seen = False
#         update_seen = False
        
#         for token in parsed.tokens:
#             # Handle UPDATE statements
#             if token.ttype is Keyword and token.value.upper() == 'UPDATE':
#                 update_seen = True
#                 continue
            
#             if update_seen and isinstance(token, Identifier):
#                 tables.append(token.get_real_name())
#                 update_seen = False
            
#             # Handle SELECT statements
#             if from_seen:
#                 if isinstance(token, IdentifierList):
#                     for identifier in token.get_identifiers():
#                         tables.append(identifier.get_real_name())
#                 elif isinstance(token, Identifier):
#                     tables.append(token.get_real_name())
#                 from_seen = False
            
#             if token.ttype is Keyword and token.value.upper() == 'FROM':
#                 from_seen = True
        
#         return tables
    
#     def _has_id_filter(self, sql: str, id_field_name: str, record_id: Any) -> bool:
#         """Check if SQL includes ID field filter - dynamically checks for any ID field"""
#         # Pattern to match id_field = <value> or id_field=<value>
#         # Escape special regex characters in id_field_name and record_id
#         escaped_id_field = re.escape(id_field_name)
#         escaped_record_id = re.escape(str(record_id))
#         pattern = rf"{escaped_id_field}\s*=\s*{escaped_record_id}"
#         has_filter = re.search(pattern, sql, re.IGNORECASE) is not None
#         if has_filter:
#             print(f"[VALIDATION] Found {id_field_name} filter")
#         return has_filter


# # ============================================================================
# # 6. LLM QUERY GENERATOR
# # ============================================================================

# class QueryGenerator:
#     def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
#         self.client = OpenAI(api_key=config.openai_api_key)
#         self.schema = schema

#     def generate_sql(self, natural_query: str, validated_user: Dict = None) -> tuple[str, bool]:
#         """Generate SQL from natural language using LLM. Returns (sql, is_write)"""
#         print("\n" + "="*80)
#         print("LLM SQL GENERATION")
#         print("="*80)
#         print(f"Natural Language Query: {natural_query}")
        
#         # Extract ID and table information from validated_user dynamically
#         record_id = None
#         record_table = None
#         id_field_name = None
        
#         if validated_user:
#             record_id = validated_user.get('user_id')  # Can be user_id, patient_id, etc.
#             record_table = validated_user.get('table')
#             record_data = validated_user.get('data', {})
            
#             # Dynamically find the ID field name from the record
#             for field_name in ['user_id', 'patient_id', 'customer_id', 'account_id', 'id']:
#                 if field_name in record_data and record_data[field_name] is not None:
#                     id_field_name = field_name
#                     break
            
#             # If no standard ID field found, try to derive from table name
#             if not id_field_name and record_table:
#                 if '_' in record_table:
#                     id_field_name = f"{record_table.split('_')[0]}_id"
#                 else:
#                     id_field_name = f"{record_table}_id"
            
#             print(f"[LLM] Record ID: {record_id}")
#             print(f"[LLM] Record Table: {record_table}")
#             print(f"[LLM] ID Field Name: {id_field_name}")
#         else:
#             print(f"[LLM] No validated user - queries will not be filtered by ID")
        
#         # Build schema context
#         schema_context = self._build_schema_context()
        
#         # Detect if this is a write operation
#         is_write = self._is_write_operation(natural_query)
#         print(f"[LLM] Detected operation type: {'WRITE' if is_write else 'READ'}")
        
#         # Build filter clause based on validated user (if available)
#         filter_clause = ""
#         if record_id is not None and id_field_name and record_table:
#             # For queries related to the validated record's table
#             filter_clause = f"WHERE {id_field_name} = {record_id}"
#         elif record_id is not None and id_field_name:
#             # For queries that might reference the validated record
#             filter_clause = f"WHERE {id_field_name} = {record_id}"
        
#         # Build example strings outside f-string to avoid backslash issues
#         validated_context = ""
#         filtering_rules = ""
#         examples_section = ""
        
#         if validated_user and record_id and id_field_name:
#             validated_context = f"""
#     VALIDATED RECORD CONTEXT:
#     - Validated Record ID: {record_id}
#     - Validated Record Table: {record_table if record_table else 'N/A'}
#     - ID Field Name: {id_field_name}
#     - When querying data related to the validated record, use the ID field name and value shown above
#     - For queries about the validated record, filter by: {filter_clause}
# """
            
#             filtering_rules = f"""
#     FILTERING RULES - CRITICAL:
#     **MANDATORY FOR PERSONAL QUERIES:**
#     - If query contains "my", "mine", "me", or is about personal data (orders, payments, address, email, phone), you MUST filter by the validated record ID
#     - For personal queries, ALWAYS include: WHERE {id_field_name} = {record_id}
#     - For tables with user_id/patient_id columns (orders, payments, addresses), ALWAYS filter by the validated record ID for personal queries
#     - If the query is about general/reference data (e.g., "diagnosis code for Bronchial Asthma"), do NOT filter by user ID
#     - Use the schema to determine which tables and columns to query
#     - Join tables if needed based on foreign key relationships in the schema
# """
            
#             # Build example SQL strings
#             example_orders_sql = f"SELECT * FROM orders WHERE {id_field_name} = {record_id}"
#             example_email_sql = f"SELECT email FROM {record_table if record_table else 'users'} WHERE {id_field_name} = {record_id}"
#             example_update_sql = f"UPDATE {record_table if record_table else 'users'} SET email = 'new@example.com' WHERE {id_field_name} = {record_id}"
            
#             examples_section = f"""
#     **EXAMPLES FOR PERSONAL QUERIES (MUST INCLUDE USER ID FILTER):**

#     Query: "show my orders" or "what are my orders" or "list my orders"
#     SQL: {example_orders_sql}
#     (CRITICAL: MUST include WHERE {id_field_name} = {record_id} for personal queries)

#     Query: "what is my email" or "get my email"
#     SQL: {example_email_sql}

#     Query: "update my email to new@example.com"
#     SQL: {example_update_sql}

#     **EXAMPLE FOR GENERAL QUERIES (NO USER ID FILTER):**
#     Query: "what is the diagnosis code for Bronchial Asthma"
#     SQL: SELECT diagnosis_code FROM DiagnosesCatalog WHERE diagnosis_name LIKE '%Bronchial Asthma%'
#     (Note: This is general data, no user ID filter needed)
# """
#         else:
#             filtering_rules = """
#     FILTERING RULES - CRITICAL:
#     - Use the schema to determine which tables and columns to query
#     - Join tables if needed based on foreign key relationships in the schema
# """
#             examples_section = """
#     EXAMPLES:

#     Query: "what is my email"
#     SQL: SELECT email FROM users WHERE user_id = ?

#     Query: "update my email to new@example.com"
#     SQL: UPDATE users SET email = 'new@example.com' WHERE user_id = ?
# """
        
#         prompt = f"""You are a SQL query generator for MySQL. Convert natural language to SQL.

#     DATABASE SCHEMA:
#     {schema_context}

#     CRITICAL RULES - FOLLOW EXACTLY:
#     1. Generate ONLY ONE SQL statement - no semicolons, no multiple queries
#     2. **MOST IMPORTANT**: Only use EXACT table and column names from the schema above - DO NOT invent or guess column names
#     3. **MOST IMPORTANT**: Check the schema carefully - if a column doesn't exist in the schema, DO NOT use it
#     4. **MOST IMPORTANT**: Use the exact column names as shown in the schema (case-sensitive)
#     5. Use proper SQL syntax for MySQL
#     6. Return ONLY the SQL query, no explanation, no markdown, no code blocks
#     7. DO NOT chain multiple SQL statements
#     8. DO NOT use semicolons
#     9. Generate ONE query that accomplishes the task
#     10. If the query asks about something not in the schema, return an appropriate SELECT that uses existing columns
# {validated_context}
#     COLUMN NAME VALIDATION:
#     - Before using any column name, verify it exists in the schema above
#     - Use EXACT column names as shown (e.g., if schema shows "phone_number", use "phone_number" not "phone")
#     - Use EXACT table names as shown (e.g., if schema shows "PatientsRegistry", use "PatientsRegistry" not "patients")
#     - If unsure about a column name, use the closest match from the schema
#     - DO NOT create column names that don't exist in the schema

#     OPERATION TYPE DETECTION:
#     - If query contains "update", "change", "set", "modify", "edit" → Generate UPDATE statement
#     - If query contains "add", "create", "insert" → Generate INSERT statement
#     - If query contains "delete", "remove" → Generate DELETE statement
#     - If query contains "retrieve", "get", "show", "what is", "find" → Generate SELECT statement
#     - Otherwise → Generate SELECT statement
# {filtering_rules}
# {examples_section}
#     USER QUERY: {natural_query}

#     SQL:"""
        
#         print(f"\n[LLM] Sending prompt to OpenAI...")
#         print(f"[LLM] Prompt length: {len(prompt)} characters")
        
#         response = self.client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0
#         )
        
#         sql = response.choices[0].message.content.strip()
#         sql = sql.replace('```sql', '').replace('```', '').strip()
        
#         # VALIDATION: Remove any trailing semicolons
#         sql = sql.rstrip(';').strip()
        
#         # VALIDATION: Check for multiple statements
#         if ';' in sql:
#             print(f"[LLM] ⚠️  Multiple statements detected, taking only first statement")
#             sql = sql.split(';')[0].strip()
        
#         # POST-PROCESSING: Enforce user filtering for personal queries
#         if validated_user and record_id and id_field_name:
#             sql = self._enforce_user_filter(sql, natural_query, id_field_name, record_id, is_write)
        
#         print(f"\n[LLM] ✅ SQL Generated:")
#         print(f"[LLM] {sql}")
#         print(f"[LLM] Operation type: {'WRITE' if is_write else 'READ'}")
#         print("="*80 + "\n")
        
#         return sql, is_write
    
#     def _enforce_user_filter(self, sql: str, natural_query: str, id_field_name: str, record_id: Any, is_write: bool) -> str:
#         """Enforce user ID filtering for personal queries if missing - AFTER validation, all queries should be filtered by user"""
#         query_lower = natural_query.lower()
#         sql_upper = sql.upper()
        
#         # Check if user filter already exists
#         pattern = rf"{re.escape(id_field_name)}\s*=\s*{re.escape(str(record_id))}"
#         has_user_filter = re.search(pattern, sql, re.IGNORECASE) is not None
        
#         if has_user_filter:
#             return sql  # Filter already exists, no need to add
        
#         # Detect if this is a general/reference query (should NOT be filtered by user)
#         general_keywords = ['diagnosis', 'treatment protocol', 'catalog', 'code for', 'lookup reference', 'what is the diagnosis']
#         is_general_query = any(keyword in query_lower for keyword in general_keywords)
        
#         # General reference tables that don't need user filtering (exact table names from schema)
#         general_table_patterns = ['diagnosiscatalog', 'treatmentprotocols']
#         query_involves_general_table = any(
#             pattern.upper() in sql_upper for pattern in general_table_patterns
#         )
        
#         # If it's a general query about reference data, don't filter by user
#         if is_general_query or query_involves_general_table:
#             print(f"[LLM] General/reference query detected - skipping user filter")
#             return sql
        
#         # For UPDATE/DELETE operations, always require user filter (security)
#         if is_write:
#             # Check if WHERE clause exists
#             if 'WHERE' not in sql_upper:
#                 # Add WHERE clause
#                 if 'SET' in sql_upper:  # UPDATE statement
#                     sql = sql + f" WHERE {id_field_name} = {record_id}"
#                     print(f"[LLM] ⚠️  Added missing user filter for UPDATE: {id_field_name} = {record_id}")
#                 elif sql_upper.strip().startswith('DELETE'):
#                     # For DELETE, add WHERE clause
#                     table_match = re.search(r'DELETE\s+FROM\s+(\w+)', sql_upper, re.IGNORECASE)
#                     if table_match:
#                         table_name = table_match.group(1)
#                         sql = f"DELETE FROM {table_name} WHERE {id_field_name} = {record_id}"
#                         print(f"[LLM] ⚠️  Added missing user filter for DELETE: {id_field_name} = {record_id}")
#             else:
#                 # WHERE exists but no user filter - add it with AND
#                 if not is_general_query:
#                     sql = sql + f" AND {id_field_name} = {record_id}"
#                     print(f"[LLM] ⚠️  Added missing user filter: {id_field_name} = {record_id}")
        
#         # For SELECT queries - after validation, ALWAYS filter by user_id if table has user_id column
#         elif not is_write:
#             # Extract table name from SQL - handle multiple FROM clauses (JOINs)
#             from_matches = list(re.finditer(r'FROM\s+(\w+)', sql_upper, re.IGNORECASE))
#             if from_matches:
#                 # Get the first FROM clause (main table)
#                 main_from = from_matches[0]
#                 table_name = main_from.group(1)
#                 table_name_lower = table_name.lower()
                
#                 # Check if table has user_id/patient_id column (from schema) - case-insensitive table matching
#                 has_id_column = False
#                 schema_table_key = None
                
#                 # Find table in schema (case-insensitive)
#                 for schema_table in self.schema.schema_cache.keys():
#                     if schema_table.lower() == table_name_lower:
#                         schema_table_key = schema_table
#                         break
                
#                 if schema_table_key:
#                     columns = self.schema.schema_cache[schema_table_key]['columns']
#                     # Check if this table has a user_id/patient_id column
#                     has_id_column = any(
#                         'user_id' in col.lower() or 
#                         'patient_id' in col.lower() or 
#                         col.lower() == id_field_name.lower() or
#                         (col.lower().endswith('_id') and ('user' in col.lower() or 'patient' in col.lower() or 'customer' in col.lower()))
#                         for col in columns
#                     )
                    
#                     print(f"[LLM] Table {table_name} has ID column: {has_id_column}")
                
#                 # If table has user_id column and it's not a general query, ALWAYS add filter
#                 if has_id_column and not is_general_query and not query_involves_general_table:
#                     # Check if WHERE clause exists
#                     if 'WHERE' not in sql_upper:
#                         # Insert WHERE clause after table name
#                         # Find the FROM clause position
#                         from_pos = main_from.start()
#                         from_end = main_from.end()
                        
#                         # Get the part after FROM table_name
#                         after_from = sql[from_end:]
                        
#                         # Check if there's a JOIN, ORDER BY, GROUP BY, etc. right after
#                         next_keyword_match = re.search(r'\s+(JOIN|ORDER|GROUP|HAVING|LIMIT|;|$)', after_from, re.IGNORECASE)
#                         if next_keyword_match:
#                             # Insert WHERE before the next keyword
#                             insert_pos = from_end + next_keyword_match.start()
#                             sql = sql[:insert_pos] + f" WHERE {id_field_name} = {record_id} " + sql[insert_pos:]
#                         else:
#                             # No keyword after, append WHERE
#                             sql = sql[:from_end] + f" WHERE {id_field_name} = {record_id} " + sql[from_end:]
                        
#                         print(f"[LLM] ⚠️  Added missing user filter for SELECT on {table_name}: {id_field_name} = {record_id}")
#                         print(f"[LLM] Modified SQL: {sql}")
#                     else:
#                         # WHERE exists but no user filter - add it with AND
#                         # Find position before ORDER BY, GROUP BY, LIMIT, etc.
#                         order_match = re.search(r'\s+(ORDER\s+BY|GROUP\s+BY|HAVING|LIMIT)\s+', sql_upper)
#                         if order_match:
#                             # Insert before ORDER/GROUP/LIMIT
#                             insert_pos = order_match.start()
#                             sql = sql[:insert_pos] + f" AND {id_field_name} = {record_id} " + sql[insert_pos:]
#                         else:
#                             # No ORDER/GROUP/LIMIT, append at end of WHERE clause
#                             sql = sql + f" AND {id_field_name} = {record_id}"
#                         print(f"[LLM] ⚠️  Added missing user filter with AND: {id_field_name} = {record_id}")
#                         print(f"[LLM] Modified SQL: {sql}")
        
#         return sql
    
#     def _is_write_operation(self, query: str) -> bool:
#         """Detect if query is a write operation"""
#         query_lower = query.lower().strip()
        
#         # Explicit READ keywords - prioritize these
#         read_keywords = [
#             'retrieve', 'get', 'show', 'display', 'find', 'fetch',
#             'what is', 'what are', 'tell me', 'give me', 'list'
#         ]
        
#         # Check for read keywords first
#         if any(keyword in query_lower for keyword in read_keywords):
#             print(f"[LLM] Detected READ operation (found: {[k for k in read_keywords if k in query_lower]})")
#             return False
        
#         # Write keywords
#         write_keywords = [
#             'update', 'change', 'set', 'modify', 'edit',
#             'insert', 'add', 'create',
#             'delete', 'remove'
#         ]
        
#         is_write = any(keyword in query_lower for keyword in write_keywords)
        
#         if is_write:
#             print(f"[LLM] Detected WRITE operation (found: {[k for k in write_keywords if k in query_lower]})")
        
#         return is_write
#     def _build_schema_context(self) -> str:
#         """Build schema description for LLM"""
#         context = []
#         for table, info in self.schema.schema_cache.items():
#             cols = ', '.join(info['columns'])
#             context.append(f"Table: {table}\nColumns: {cols}")
            
#             # Add column details
#             col_details = []
#             for col_info in info['column_details']:
#                 col_name = col_info['COLUMN_NAME']
#                 col_type = col_info['DATA_TYPE']
#                 col_details.append(f"  - {col_name} ({col_type})")
#             if col_details:
#                 context.append('\n'.join(col_details))
            
#             # Add foreign keys
#             if 'foreign_keys' in info:
#                 for fk in info['foreign_keys']:
#                     context.append(f"  FK: {fk['column']} -> {fk['references']}")
        
#         return '\n\n'.join(context)


# # ============================================================================
# # 7. RESPONSE FORMATTER
# # ============================================================================

# class ResponseFormatter:
#     def __init__(self, config: DatabaseConfig):
#         self.client = OpenAI(api_key=config.openai_api_key)
    
#     def format_to_nlp(self, query: str, results: Any) -> str:
#         """Format database results to natural language"""
#         print("\n" + "="*80)
#         print("NLP RESPONSE FORMATTING")
#         print("="*80)
#         print(f"Original Query: {query}")
        
#         # Handle write operation results
#         if isinstance(results, dict) and 'success' in results:
#             if results['success']:
#                 rows = results.get('rows_affected', 0)
#                 if rows == 0:
#                     # No rows were affected - this means no matching records found
#                     response = "No matching records found to update. The update operation completed, but no records matched the specified criteria."
#                     print(f"[NLP] Write operation response (0 rows): {response}")
#                     print("="*80 + "\n")
#                     return response
#                 else:
#                     response = f"Successfully updated {rows} record(s)."
#                     print(f"[NLP] Write operation response: {response}")
#                     print("="*80 + "\n")
#                     return response
#             else:
#                 error = results.get('error', 'Unknown error')
#                 response = f"Update failed: {error}"
#                 print(f"[NLP] Error response: {response}")
#                 print("="*80 + "\n")
#                 return response
        
#         # Handle read operation results
#         if not results:
#             print(f"[NLP] No results found")
#             print("="*80 + "\n")
#             return "No records found."
        
#         serialized = []
#         for row in results:
#             serialized.append({k: serialize_result(v) for k, v in row.items()})
        
#         print(f"[NLP] Results to format: {len(serialized)} records")
#         print(f"[NLP] Sample data: {serialized[0] if serialized else 'N/A'}")
        
#         prompt = f"""You are a data formatter. Your ONLY job is to convert database query results into a natural language answer with the actual data values. You are NOT an agent, assistant, or chatbot. Do NOT add greetings, questions, or follow-up statements.

# USER'S QUESTION: {query}

# DATABASE RESULTS:
# {json.dumps(serialized, indent=2)}

# STRICT RULES - FOLLOW EXACTLY:
# 1. **ONLY return the requested data** - Include the actual values from the database results.
# 2. **NO greetings** - Do NOT say "Hi", "Hello", "Thank you", etc.
# 3. **NO follow-up questions** - Do NOT ask "How can I assist you?", "Can I help you?", etc.
# 4. **NO acknowledgments** - Do NOT say "I have your...", "I found...", "Retrieving...", etc.
# 5. **Just the facts** - State the data directly in natural language.
# 6. **Be concise** - 1-2 sentences maximum, stating only the requested information.

# EXAMPLES:

# Question: "get customer email address"
# Data: [{{"email": "xxxx@example.com", "name": "xxx"}}]
# CORRECT: "Your email address is xxxx@example.com."
# WRONG: "Hi Sai, how can I help you today?" (contains greeting and question)

# Question: "what is my phone number"
# Data: [{{"phone": "xxxxxxxx", "name": "Sai"}}]
# CORRECT: "Your phone number is xxxxxxxxx."
# WRONG: "I found your record." (no data included)

# Question: "account details"
# Data: [{{"name": "Sai", "email": "sai@example.com", "phone": "9876543210"}}]
# CORRECT: "Name: Sai, Email: sai@example.com, Phone: 9876543210."

# CRITICAL: You are a TOOL, not an AGENT. Return ONLY the data in natural language. No conversation, no questions, no greetings, no acknowledgments.

# Answer:"""
        
#         print(f"\n[NLP] Sending to OpenAI for formatting...")
        
#         response = self.client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0
#         )
        
#         nlp_answer = response.choices[0].message.content.strip()
        
#         print(f"\n[NLP] ✅ Formatted response:")
#         print(f"[NLP] {nlp_answer}")
#         print("="*80 + "\n")
        
#         return nlp_answer


# # ============================================================================
# # 8. SESSION MANAGER
# # ============================================================================

# class SessionManager:
#     def __init__(self):
#         self.sessions = {}
#         print("\n[SESSION] Session Manager initialized")
    
#     def create_session(self, conversation_id: str, user_data: Dict):
#         self.sessions[conversation_id] = user_data
#         print(f"\n[SESSION] Created session: {conversation_id}")
#         print(f"[SESSION] User ID: {user_data.get('user_id')}")
#         print(f"[SESSION] Table: {user_data.get('table')}")
    
#     def get_session(self, conversation_id: str) -> Optional[Dict]:
#         session = self.sessions.get(conversation_id)
#         if session:
#             print(f"\n[SESSION] Retrieved session: {conversation_id}")
#             print(f"[SESSION] User ID: {session.get('user_id')}")
#         else:
#             print(f"\n[SESSION] No session found for: {conversation_id}")
#         return session
    
#     def is_validated(self, conversation_id: str) -> bool:
#         return conversation_id in self.sessions


# # ============================================================================
# # 9. MAIN SQL SERVER
# # ============================================================================

# class SQLMCPServer:
#     def __init__(self):
#         self.config = DatabaseConfig()
#         self.db = DatabaseConnection(self.config)
#         self.schema = None
#         self.validator = None
#         self.query_gen = None
#         self.sql_validator = None
#         self.response_formatter = None
#         self.session_manager = SessionManager()
        
#     def initialize(self):
#         print("\n" + "="*80)
#         print("INITIALIZING SQL SERVER")
#         print("="*80)
        
#         if not self.db.connect():
#             raise Exception("Failed to connect to database")
        
#         self.schema = SchemaDiscovery(self.db)
#         self.schema.build_full_schema()
        
#         self.validator = UserValidator(self.db, self.schema)
#         self.query_gen = QueryGenerator(self.config, self.schema)
#         self.sql_validator = SQLValidator(self.schema)
#         self.response_formatter = ResponseFormatter(self.config)
        
#         print("\n✅ SQL Server initialized and ready!")
#         print("="*80 + "\n")
    
#     def handle_query(self, user_query: str) -> Dict:
#         """Handle both read and write queries"""
#         print("\n" + "="*80)
#         print("HANDLING USER QUERY")
#         print("="*80)
#         print(f"Query: {user_query}")
        
#         if not self.validator.is_validated():
#             error = 'Session expired or user not validated'
#             print(f"[QUERY] ❌ {error}")
#             print("="*80 + "\n")
#             return {'status': 'error', 'message': error}

#         validated_user = self.validator.validated_user
#         user_id = validated_user.get('user_id')
#         record_table = validated_user.get('table')
#         print(f"[QUERY] Record ID: {user_id}")
#         print(f"[QUERY] Record Table: {record_table}")
        
#         try:
#             # Generate SQL - pass validated_user so it can use the correct table and ID field
#             sql, is_write = self.query_gen.generate_sql(user_query, validated_user)
            
#             print(f"\n[QUERY] Generated SQL: {sql}")
#             print(f"[QUERY] Operation Type: {'WRITE' if is_write else 'READ'}")
            
#             # Validate SQL - pass validated_user so it can check for correct ID field
#             is_valid, msg = self.sql_validator.validate_query(sql, validated_user)
            
#             if not is_valid:
#                 print(f"[QUERY] ❌ Query validation failed: {msg}")
#                 print("="*80 + "\n")
#                 return {'status': 'error', 'message': f'Invalid query: {msg}'}
            
#             print(f"[QUERY] ✅ SQL Query Validated")
            
#             # Execute query
#             results = self.db.execute_query(sql, is_write=is_write)
            
#             if is_write:
#                 # For write operations
#                 rows_affected = results.get('rows_affected', 0) if isinstance(results, dict) else 0
#                 if rows_affected == 0:
#                     print(f"[QUERY] Write operation completed with 0 rows affected - no matching records found")
#                 else:
#                     print(f"[QUERY] Write operation completed - {rows_affected} row(s) affected")
#                 nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
#             else:
#                 # For read operations
#                 print(f"[QUERY] Read operation completed: {len(results) if isinstance(results, list) else 0} record(s) found")
#                 nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
#             print(f"\n[QUERY] ✅ Final Response: {nlp_answer}")
#             print("="*80 + "\n")
            
#             # Safe count calculation
#             try:
#                 if isinstance(results, list):
#                     count = len(results)
#                 elif isinstance(results, dict):
#                     count = results.get('rows_affected', 0)
#                 else:
#                     count = 0
#             except:
#                 count = 0
            
#             # For write operations with 0 rows affected, still return success but the message will indicate no records found
#             return {
#                 'status': 'success',
#                 'answer': nlp_answer,
#                 'sql': sql,
#                 'count': count
#             }
            
#         except Exception as e:
#             error = str(e)
#             print(f"[QUERY] ❌ Error processing query: {error}")
#             import traceback
#             print(f"[QUERY] Traceback: {traceback.format_exc()}")
#             print("="*80 + "\n")
#             return {'status': 'error', 'message': error}
#     def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
#         """Validate user and create session"""
#         result = self.validator.validate_user(identifier_type, identifier_value)
        
#         if result:
#             return {
#                 'status': 'validated',
#                 'message': 'User verified successfully',
#                 'user_id': result['user_id']
#             }
#         else:
#             return {
#                 'status': 'failed',
#                 'message': 'User not found'
#             }


# # ============================================================================
# # 10. FASTAPI SERVER
# # ============================================================================

# app = FastAPI()
# server = SQLMCPServer()


# @app.on_event("startup")
# async def startup():
#     print("\n" + "="*80)
#     print("FASTAPI SERVER STARTING")
#     print("="*80)
#     server.initialize()
#     print("="*80 + "\n")


# class QueryRequest(BaseModel):
#     query: Optional[str] = ""  # ← Make it optional with empty default
#     phone: Optional[str] = None
#     session_id: str

# @app.post("/query")
# async def query_endpoint(data: QueryRequest):
#     """
#     Main query endpoint - handles both validation and queries
#     """
#     print("\n" + "="*80)
#     print("API REQUEST RECEIVED")
#     print("="*80)
#     print(f"Session ID: {data.session_id}")
#     print(f"Phone: {data.phone if data.phone else 'Not provided'}")
#     print(f"Query: {data.query if data.query else 'Not provided'}")
#     print("="*80)
    
#     conv_id = data.session_id
    
#     # CRITICAL: Don't use cached session for validation
#     session = server.session_manager.get_session(conv_id)

#     # If no session exists, validate user first
#     if not session:
#         print("\n[API] No existing session found - validation required")
        
#         if not data.phone:
#             response = {"answer": "Please provide your phone number to continue."}
#             print(f"[API] Response: {response}")
#             return response
        
#         print(f"[API] Validating user with phone: {data.phone}")
        
#         # Validate using phone number
#         user = server.validator.validate_user('phone', data.phone)
#         if not user:
#             response = {"answer": "Invalid phone number. Please try again."}
#             print(f"[API] Response: {response}")
#             return response
        
#         # Create session with validated user
#         server.session_manager.create_session(conv_id, user)
#         server.validator.validated_user = user
        
#         print(f"[API] User validated and session created")
        
#         # If no query provided, just return validation success
#         if not data.query or not data.query.strip():
#             response = {"answer": "Account verified successfully. How can I help you?"}
#             print(f"[API] Response: {response}")
#             return response
#     else:
#         # Restore validated user from existing session
#         print(f"[API] Restoring existing session")
#         server.validator.validated_user = session
    
#     # CRITICAL: Check if query exists before processing
#     if not data.query or not data.query.strip():
#         response = {"answer": "How can I help you today?"}
#         print(f"[API] Response: {response}")
#         return response
    
#     # Process the query - THIS MUST EXECUTE
#     print(f"\n[API] ===== PROCESSING QUERY START =====")
    
#     try:
#         query_response = server.handle_query(data.query.strip())
        
#         print(f"[API] ===== PROCESSING QUERY END =====")
#         print(f"[API] Query response status: {query_response.get('status')}")
#         print(f"[API] Query response answer: {query_response.get('answer')}")
        
#         final_response = {
#             "answer": query_response.get('answer', query_response.get('message', 'Error processing query'))
#         }
        
#     except Exception as e:
#         print(f"[API] ❌ Exception in query processing: {str(e)}")
#         import traceback
#         print(f"[API] Traceback: {traceback.format_exc()}")
#         final_response = {"answer": f"Error: {str(e)}"}
    
#     print(f"\n[API] Final Response: {final_response}")
#     print("="*80 + "\n")
    
#     return final_response
























































































































































































































































































import os
from dotenv import load_dotenv
import pymysql
from pymysql import cursors
from typing import Dict, List, Optional, Any, Tuple
import json
from openai import OpenAI
import sqlparse
from sqlparse.sql import IdentifierList, Identifier, Where
from sqlparse.tokens import Keyword, DML
from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn
import datetime
import decimal
import re


def serialize_result(obj):
    """Serialize database results for JSON compatibility"""
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return obj


def normalize_phone_variants(phone: Optional[str]) -> Tuple[List[str], Optional[str]]:
    """
    Generate phone number candidates for matching and return preferred normalized value.
    - Returns (candidates, normalized_local)
    """
    if not phone:
        return [], None

    digits_only = re.sub(r"\D", "", phone)
    candidates: List[str] = []

    if phone:
        candidates.append(phone)
    if digits_only:
        candidates.append(digits_only)
        candidates.append(f"+{digits_only}")
        if len(digits_only) > 10:
            local_digits = digits_only[-10:]
            candidates.append(local_digits)
            candidates.append(f"+{local_digits}")
        else:
            local_digits = digits_only
    else:
        local_digits = None

    # Deduplicate while preserving order
    seen = set()
    unique_candidates: List[str] = []
    for candidate in candidates:
        if candidate and candidate not in seen:
            unique_candidates.append(candidate)
            seen.add(candidate)

    return unique_candidates, local_digits


load_dotenv()


# ============================================================================
# 1. DATABASE CONFIGURATION
# ============================================================================

class DatabaseConfig:
    def __init__(self):
        self.db_host = os.getenv('DB_HOST')
        self.db_port = os.getenv('DB_PORT', '3306')
        self.db_name = os.getenv('DB_NAME')
        self.db_user = os.getenv('DB_USER')
        self.db_password = os.getenv('DB_PASSWORD')
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self._validate()
        
        print("\n" + "="*80)
        print("DATABASE CONFIGURATION")
        print("="*80)
        print(f"Host: {self.db_host}:{self.db_port}")
        print(f"Database: {self.db_name}")
        print(f"User: {self.db_user}")
        print(f"OpenAI API Key: {'*' * 20}{self.openai_api_key[-4:] if self.openai_api_key else 'NOT SET'}")
        print("="*80 + "\n")
    
    def _validate(self):
        required = {
            'DB_HOST': self.db_host,
            'DB_NAME': self.db_name,
            'DB_USER': self.db_user,
            'DB_PASSWORD': self.db_password,
            'OPENAI_API_KEY': self.openai_api_key
        }
        missing = [k for k, v in required.items() if not v]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")


# ============================================================================
# 2. DATABASE CONNECTION
# ============================================================================

class DatabaseConnection:
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.connection = None
        
    def connect(self):
        print("\n[CONNECTION] Attempting to connect to MySQL...")
        try:
            self.connection = pymysql.connect(
                host=self.config.db_host,
                port=int(self.config.db_port),
                user=self.config.db_user,
                password=self.config.db_password,
                database=self.config.db_name,
                charset='utf8mb4',
                cursorclass=cursors.DictCursor,
                ssl=None,
                autocommit=False
            )
            print(f"[CONNECTION] ✅ Successfully connected to MySQL database: {self.config.db_name}")
            return True
        except Exception as e:
            print(f"[CONNECTION] ❌ Connection failed: {e}")
            return False
    # qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq
    def ensure_connection(self):
        try:
            if not self.connection or not self.connection.open:
                print("[CONNECTION] Connection closed, reconnecting...")
                return self.connect()
            self.connection.ping(reconnect=True)
            return True
        except:
            print("[CONNECTION] Ping failed, reconnecting...")
            return self.connect()
    
    def execute_query(self, query: str, params: tuple = None, is_write: bool = False):
        """Execute query with transaction support for writes"""
        # COMMENTED: Verbose query execution logging
        # print("\n" + "="*80)
        # print("EXECUTING QUERY")
        # print("="*80)
        # print(f"Query Type: {'WRITE (DML)' if is_write else 'READ'}")
        # print(f"SQL: {query}")
        # if params:
        #     print(f"Parameters: {params}")
        # print("="*80)
        
        self.ensure_connection()
        
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
                
                if is_write:
                    self.connection.commit()
                    rows_affected = cursor.rowcount
                    # COMMENTED: Verbose write operation logging
                    print(f"[EXECUTE] ✅ Write operation successful")
                    print(f"[EXECUTE] Rows affected: {rows_affected}")
                    print("="*80 + "\n")
                    return {"success": True, "rows_affected": rows_affected}
                else:
                    results = cursor.fetchall()
                    # COMMENTED: Verbose query result logging
                    print(f"[EXECUTE] ✅ Query executed successfully")
                    print(f"[EXECUTE] Rows returned: {len(results)}")
                    if results:
                        print(f"[EXECUTE] Sample result: {results[0] if len(results) > 0 else 'N/A'}")
                    print("="*80 + "\n")
                    return results
                    
        except Exception as e:
            if is_write:
                self.connection.rollback()
                print(f"[EXECUTE] ❌ Write operation failed, rolled back")
            print(f"[EXECUTE] ❌ Error: {str(e)}")
            print("="*80 + "\n")
            raise


# ============================================================================
# 3. SCHEMA DISCOVERY
# ============================================================================

class SchemaDiscovery:
    def __init__(self, db_connection: DatabaseConnection):
        self.db = db_connection
        self.schema_cache = {}
        
    def discover_all_tables(self) -> List[str]:
        """Get all table names"""
        # COMMENTED: Verbose schema discovery logging
        # print("\n[SCHEMA] Discovering all tables...")
        query = """
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
        """
        tables = self.db.execute_query(query)
        table_names = [t['TABLE_NAME'] for t in tables]
        # COMMENTED: Verbose table discovery logging
        # print(f"[SCHEMA] 📊 Discovered {len(table_names)} tables: {table_names}")
        return table_names
    
    def discover_columns(self, table_name: str) -> List[Dict]:
        """Get all columns for a table"""
        # print(f"[SCHEMA] Discovering columns for table: {table_name}")
        query = """
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """
        columns = self.db.execute_query(query, (table_name,))
        return columns
    
    def discover_foreign_keys(self) -> List[Dict]:
        """Get foreign key relationships"""
        # COMMENTED: Verbose foreign key discovery logging
        # print("\n[SCHEMA] Discovering foreign key relationships...")
        query = """
            SELECT 
                TABLE_NAME,
                COLUMN_NAME,
                REFERENCED_TABLE_NAME,
                REFERENCED_COLUMN_NAME
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = DATABASE()
            AND REFERENCED_TABLE_NAME IS NOT NULL
        """
        fks = self.db.execute_query(query)
        # COMMENTED: Verbose foreign key relationship logging
        # for fk in fks:
        #     print(f"[SCHEMA]   {fk['TABLE_NAME']}.{fk['COLUMN_NAME']} → {fk['REFERENCED_TABLE_NAME']}.{fk['REFERENCED_COLUMN_NAME']}")
        return fks
    
    def build_full_schema(self) -> Dict:
        """Build complete schema metadata"""
        # COMMENTED: Verbose schema building logging
        # print("\n" + "="*80)
        # print("BUILDING FULL SCHEMA")
        # print("="*80)
        
        tables = self.discover_all_tables()
        schema = {}
        
        for table in tables:
            columns = self.discover_columns(table)
            schema[table] = {
                'columns': [c['COLUMN_NAME'] for c in columns],
                'column_details': columns
            }
        
        fks = self.discover_foreign_keys()
        
        for fk in fks:
            table = fk['TABLE_NAME']
            if table in schema:
                if 'foreign_keys' not in schema[table]:
                    schema[table]['foreign_keys'] = []
                schema[table]['foreign_keys'].append({
                    'column': fk['COLUMN_NAME'],
                    'references': f"{fk['REFERENCED_TABLE_NAME']}.{fk['REFERENCED_COLUMN_NAME']}"
                })
        
        self.schema_cache = schema
        
        # COMMENTED: Verbose schema summary logging - keep only status
        print("[SCHEMA] ✅ Schema discovery complete")
        # COMMENTED: Detailed schema summary
        # print("\n[SCHEMA] ✅ Schema discovery complete!")
        # print("[SCHEMA] Schema Summary:")
        # for table, info in schema.items():
        #     print(f"[SCHEMA]   Table: {table}")
        #     print(f"[SCHEMA]     Columns: {', '.join(info['columns'])}")
        #     if 'foreign_keys' in info:
        #         for fk in info['foreign_keys']:
        #             print(f"[SCHEMA]     FK: {fk['column']} → {fk['references']}")
        # print("="*80 + "\n")
        
        return schema
    
    def get_schema_as_text(self) -> str:
        """Convert schema to text format for LLM"""
        schema_text = []
        for table, info in self.schema_cache.items():
            schema_text.append(f"\nTable: {table}")
            schema_text.append("Columns:")
            for col_info in info['column_details']:
                col_name = col_info['COLUMN_NAME']
                col_type = col_info['DATA_TYPE']
                is_key = " (PRIMARY KEY)" if col_info['COLUMN_KEY'] == 'PRI' else ""
                schema_text.append(f"  - {col_name} ({col_type}){is_key}")
            
            if 'foreign_keys' in info:
                schema_text.append("Foreign Keys:")
                for fk in info['foreign_keys']:
                    schema_text.append(f"  - {fk['column']} → {fk['references']}")
        
        return '\n'.join(schema_text)


# ============================================================================
# 4. LLM TABLE SELECTOR
# ============================================================================

class LLMTableSelector:
    def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
        self.client = OpenAI(api_key=config.openai_api_key)
        self.schema = schema
    
    def select_table_for_validation(self, identifier_type: str, identifier_value: str) -> Dict:
        """
        Ask LLM to select the appropriate table and column for validation
        Returns: {"table": "table_name", "column": "column_name"}
        """
        print("\n" + "="*80)
        print("LLM TABLE SELECTION FOR VALIDATION")
        print("="*80)
        print(f"Identifier Type: {identifier_type}")
        print(f"Identifier Value: {identifier_value}")
        
        schema_text = self.schema.get_schema_as_text()
        
        prompt = f"""You are a database expert. Given the following database schema, determine which table and column should be used to validate a user/customer/record.

DATABASE SCHEMA:
{schema_text}

TASK:
The user is trying to validate their identity using: {identifier_type} = {identifier_value}

CRITICAL RULES:
1. Return ONLY a JSON object with "table" and "column" fields
2. Choose the table that contains user/customer/patient/account data
3. Choose the column that matches the identifier type (phone, email, user_id, etc.)
4. If identifier_type is "phone" or "mobile", look for columns like: phone, mobile, phone_number, contact, telephone, cell
5. The table should be the primary user/customer/patient table, NOT transaction tables (orders, payments, events)
6. Return ONLY valid JSON, no explanation, no markdown, no code blocks

EXAMPLES:
{{"table": "users", "column": "phone"}}
{{"table": "customers", "column": "mobile"}}
{{"table": "patients", "column": "phone_number"}}

JSON OUTPUT:"""
        
        print(f"[LLM] Sending prompt to OpenAI for table selection...")
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0
            )
            
            result_text = response.choices[0].message.content.strip()
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            
            result = json.loads(result_text)
            
            print(f"[LLM] ✅ Table selected: {result.get('table')}")
            print(f"[LLM] ✅ Column selected: {result.get('column')}")
            print("="*80 + "\n")
            
            return result
            
        except Exception as e:
            print(f"[LLM] ❌ Error selecting table: {str(e)}")
            print("="*80 + "\n")
            return None
    
    def get_id_columns_for_table(self, table_name: str) -> List[str]:
        """
        Ask LLM to identify ID columns in a table for WHERE clause filtering
        Returns: List of ID column names
        """
        print("\n" + "="*80)
        print("LLM ID COLUMN IDENTIFICATION")
        print("="*80)
        print(f"Table: {table_name}")
        
        if table_name not in self.schema.schema_cache:
            print(f"[LLM] ❌ Table not found in schema")
            print("="*80 + "\n")
            return []
        
        table_info = self.schema.schema_cache[table_name]
        columns = table_info['columns']
        
        prompt = f"""You are a database expert. Given the following table columns, identify which columns represent user/customer/patient/record IDs.

TABLE: {table_name}
COLUMNS: {', '.join(columns)}

TASK:
Return a JSON array of column names that are ID fields (user_id, patient_id, customer_id, account_id, id, etc.)

CRITICAL RULES:
1. Return ONLY a JSON array of column names
2. Include columns that end with "_id" or are named "id"
3. Prioritize user/customer/patient/account ID fields
4. Return empty array [] if no ID columns found
5. Return ONLY valid JSON, no explanation, no markdown, no code blocks

EXAMPLES:
["user_id"]
["patient_id", "id"]
["customer_id"]
[]

JSON OUTPUT:"""
        
        print(f"[LLM] Sending prompt to OpenAI for ID column identification...")
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0
            )
            
            result_text = response.choices[0].message.content.strip()
            result_text = result_text.replace('```json', '').replace('```', '').strip()
            
            id_columns = json.loads(result_text)
            
            print(f"[LLM] ✅ ID columns identified: {id_columns}")
            print("="*80 + "\n")
            
            return id_columns
            
        except Exception as e:
            print(f"[LLM] ❌ Error identifying ID columns: {str(e)}")
            print("="*80 + "\n")
            return []


# ============================================================================
# 5. USER VALIDATION (OPTIMIZED)
# ============================================================================

class UserValidator:
    def __init__(self, db_connection: DatabaseConnection, schema: SchemaDiscovery, table_selector: LLMTableSelector):
        self.db = db_connection
        self.schema = schema
        self.table_selector = table_selector
        self.validated_user = None
    
    def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
        """
        Validate user by asking LLM to select the correct table first
        """
        print("\n" + "="*80)
        print("USER VALIDATION (OPTIMIZED)")
        print("="*80)
        print(f"Identifier Type: {identifier_type}")
        print(f"Identifier Value: {identifier_value}")
        
        # Step 1: Ask LLM to select the table and column
        selection = self.table_selector.select_table_for_validation(identifier_type, identifier_value)
        
        if not selection or 'table' not in selection or 'column' not in selection:
            print(f"[VALIDATION] ❌ LLM could not determine table/column")
            print("="*80 + "\n")
            return None
        
        target_table = selection['table']
        target_column = selection['column']
        
        print(f"[VALIDATION] Target table: {target_table}")
        print(f"[VALIDATION] Target column: {target_column}")
        
        # Step 2: Verify table exists in schema
        if target_table not in self.schema.schema_cache:
            print(f"[VALIDATION] ❌ Table {target_table} not found in schema")
            print("="*80 + "\n")
            return None
        
        # Step 3: Verify column exists in table
        table_columns = self.schema.schema_cache[target_table]['columns']
        if target_column not in table_columns:
            print(f"[VALIDATION] ❌ Column {target_column} not found in table {target_table}")
            print("="*80 + "\n")
            return None
        
        # Step 4: Prepare candidate values (for phone numbers)
        if identifier_type.lower() in ['phone', 'phone_number', 'mobile']:
            candidates, normalized_input = normalize_phone_variants(identifier_value)
        else:
            candidates = [identifier_value]
            normalized_input = None
        
        # Step 5: Query the specific table with candidates
        for candidate in candidates:
            print(f"[VALIDATION] Trying value: {candidate}")
            
            try:
                query = f"SELECT * FROM {target_table} WHERE {target_column} = %s LIMIT 1"
                result = self.db.execute_query(query, (candidate,))
                
                if result and len(result) > 0:
                    record = result[0]
                    
                    # Step 6: Get ID columns for this table
                    id_columns = self.table_selector.get_id_columns_for_table(target_table)
                    
                    # Find the actual ID value
                    record_id = None
                    id_field_name = None
                    
                    for id_col in id_columns:
                        if id_col in record and record[id_col] is not None:
                            record_id = record[id_col]
                            id_field_name = id_col
                            break
                    
                    # Fallback: if no ID column identified, try common patterns
                    if record_id is None:
                        for possible_id in ['id', 'user_id', 'customer_id', 'patient_id']:
                            if possible_id in record and record[possible_id] is not None:
                                record_id = record[possible_id]
                                id_field_name = possible_id
                                break
                    
                    stored_value = record.get(target_column)
                    _, normalized_stored = normalize_phone_variants(stored_value) if stored_value else ([], None)
                    
                    self.validated_user = {
                        'user_id': record_id,
                        'table': target_table,
                        'id_field': id_field_name,
                        'data': record,
                        'matched_column': target_column,
                        'identifier_type': identifier_type,
                        'identifier_value': identifier_value
                    }
                    
                    if normalized_stored:
                        self.validated_user['normalized_phone'] = normalized_stored
                    elif normalized_input:
                        self.validated_user['normalized_phone'] = normalized_input
                    
                    print(f"\n[VALIDATION] ✅ Record validated successfully!")
                    print(f"[VALIDATION] Record ID: {record_id}")
                    print(f"[VALIDATION] ID Field: {id_field_name}")
                    print(f"[VALIDATION] Table: {target_table}")
                    print(f"[VALIDATION] Matched Column: {target_column}")
                    print(f"[VALIDATION] Record Data: {json.dumps({k: serialize_result(v) for k, v in record.items()}, indent=2)}")
                    print("="*80 + "\n")
                    return self.validated_user
                    
            except Exception as e:
                print(f"[VALIDATION] Error querying {target_table}.{target_column} with value {candidate}: {str(e)}")
                continue
        
        # If we get here, no match was found
        print(f"\n[VALIDATION] ❌ Record not found")
        print(f"[VALIDATION] Attempted table: {target_table}")
        print(f"[VALIDATION] Attempted column: {target_column}")
        print(f"[VALIDATION] Attempted values: {candidates}")
        print("="*80 + "\n")
        return None
    
    def is_validated(self) -> bool:
        return self.validated_user is not None


# ============================================================================
# 6. SQL QUERY VALIDATOR
# ============================================================================

class SQLValidator:
    def __init__(self, schema: SchemaDiscovery):
        self.schema = schema
        self.blocked_keywords = ['DROP', 'TRUNCATE', 'ALTER', 'GRANT', 'REVOKE', 'CREATE DATABASE', 'DROP DATABASE']
        
    def validate_query(self, sql: str, validated_user: Dict = None) -> tuple[bool, str]:
        """Validate SQL query for safety"""
        print("\n" + "="*80)
        print("SQL VALIDATION")
        print("="*80)
        print(f"SQL: {sql}")
        
        if validated_user:
            record_id = validated_user.get('user_id')
            id_field = validated_user.get('id_field')
            print(f"[VALIDATION] Record ID: {record_id}")
            print(f"[VALIDATION] ID Field: {id_field}")
        
        sql_upper = sql.upper()
        
        # Check for blocked keywords
        for keyword in self.blocked_keywords:
            if keyword in sql_upper:
                error = f"❌ Blocked keyword: {keyword}"
                print(f"[VALIDATION] {error}")
                print("="*80 + "\n")
                return False, error
        
        # Determine query type
        is_select = sql_upper.strip().startswith('SELECT')
        is_update = sql_upper.strip().startswith('UPDATE')
        is_insert = sql_upper.strip().startswith('INSERT')
        is_delete = sql_upper.strip().startswith('DELETE')
        
        query_type = "UNKNOWN"
        if is_select:
            query_type = "SELECT"
        elif is_update:
            query_type = "UPDATE"
        elif is_insert:
            query_type = "INSERT"
        elif is_delete:
            query_type = "DELETE"
        
        print(f"[VALIDATION] Query Type: {query_type}")
        
        # Parse SQL to extract tables
        try:
            parsed = sqlparse.parse(sql)[0]
            tables = self._extract_tables(parsed)
            print(f"[VALIDATION] Tables involved: {tables}")
            
            # Validate tables exist
            for table in tables:
                if table not in self.schema.schema_cache:
                    error = f"❌ Unknown table: {table}"
                    print(f"[VALIDATION] {error}")
                    print("="*80 + "\n")
                    return False, error
        except Exception as e:
            print(f"[VALIDATION] Warning: Could not parse SQL: {str(e)}")
        
        print(f"[VALIDATION] ✅ Query validated successfully")
        print("="*80 + "\n")
        return True, "✅ Query validated"
    
    def _extract_tables(self, parsed) -> List[str]:
        """Extract table names from parsed SQL"""
        tables = []
        from_seen = False
        update_seen = False
        
        for token in parsed.tokens:
            if token.ttype is Keyword and token.value.upper() == 'UPDATE':
                update_seen = True
                continue
            
            if update_seen and isinstance(token, Identifier):
                tables.append(token.get_real_name())
                update_seen = False
            
            if from_seen:
                if isinstance(token, IdentifierList):
                    for identifier in token.get_identifiers():
                        tables.append(identifier.get_real_name())
                elif isinstance(token, Identifier):
                    tables.append(token.get_real_name())
                from_seen = False
            
            if token.ttype is Keyword and token.value.upper() == 'FROM':
                from_seen = True
        
        return tables


# ============================================================================
# 7. LLM QUERY GENERATOR (OPTIMIZED)
# ============================================================================

class QueryGenerator:
    def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
        self.client = OpenAI(api_key=config.openai_api_key)
        self.schema = schema

    def generate_sql(self, natural_query: str, validated_user: Dict = None) -> tuple[str, bool]:
        """Generate SQL from natural language using LLM with dynamic WHERE clause"""
        print("\n" + "="*80)
        print("LLM SQL GENERATION")
        print("="*80)
        print(f"Natural Language Query: {natural_query}")
        
        # Extract dynamic information from validated user
        record_id = None
        record_table = None
        id_field_name = None
        
        if validated_user:
            record_id = validated_user.get('user_id')
            record_table = validated_user.get('table')
            id_field_name = validated_user.get('id_field')
            
            print(f"[LLM] Record ID: {record_id}")
            print(f"[LLM] Record Table: {record_table}")
            print(f"[LLM] ID Field Name: {id_field_name}")
        
        # Build schema context
        schema_context = self._build_schema_context()
        
        # Detect if this is a write operation
        is_write = self._is_write_operation(natural_query)
        print(f"[LLM] Detected operation type: {'WRITE' if is_write else 'READ'}")
        
        # Build user context for prompt
        user_context = ""
        filtering_rules = ""
        
        if validated_user and record_id and id_field_name:
            user_context = f"""
VALIDATED USER CONTEXT:
- User Record ID: {record_id}
- User Table: {record_table}
- ID Field Name: {id_field_name}
- When the query is about "my" or "me", this refers to the validated user with ID {record_id}
"""
            
            filtering_rules = f"""
FILTERING RULES - CRITICAL:
**MANDATORY FOR PERSONAL QUERIES:**
- If query contains "my", "mine", "me", or is about personal data, you MUST filter by: WHERE {id_field_name} = {record_id}
- For personal queries on tables with user_id/patient_id/customer_id columns, ALWAYS include WHERE clause
- For general/reference data queries (e.g., "diagnosis code for X"), do NOT filter by user ID
- Use the schema to determine which tables need user filtering

**UPDATE QUERIES - CRITICAL RULES:**
- For UPDATE queries that mention a specific product/item name (e.g., "heater", "keyboard", "mouse"), you MUST include the product name filter
- Check the schema above for product-related columns (e.g., product_name, product, item_name, name)
- If a product name column exists in the schema, you MUST use it in the WHERE clause to avoid updating all records
- Format: UPDATE table SET column = value WHERE {id_field_name} = {record_id} AND product_column = 'product_name'
- Example: "update price of heater to 2900" → UPDATE orders SET price = 2900 WHERE user_id = {record_id} AND product_name = 'heater'
- **NEVER update all records** - always include product name filter when product is mentioned

**SELECT QUERIES - SIMPLICITY RULES:**
- For SELECT queries, prefer simpler queries with just user_id filter
- Only add product_name or date filters if you're 100% sure those columns exist in the schema
- When in doubt, use simpler query with just user_id filter

**EXAMPLES:**
Query: "show my orders"
SQL: SELECT * FROM orders WHERE user_id = {record_id}

Query: "what is my email"
SQL: SELECT email FROM {record_table} WHERE {id_field_name} = {record_id}

Query: "price of keyboard"
SQL: SELECT price FROM orders WHERE user_id = {record_id}
(Note: Use simple query with just user_id filter - don't add product_name or order_date conditions unless you're 100% sure those columns exist)

Query: "update my phone to 1234567890"
SQL: UPDATE {record_table} SET phone = '1234567890' WHERE {id_field_name} = {record_id}

Query: "update price of heater to 2900"
SQL: UPDATE orders SET price = 2900 WHERE user_id = {record_id} AND product_name = 'heater'
(CRITICAL: Must include product_name filter to avoid updating all orders)

Query: "update price of keyboard to 3000"
SQL: UPDATE orders SET price = 3000 WHERE user_id = {record_id} AND product_name = 'keyboard'
(CRITICAL: Must include product_name filter to avoid updating all orders)

Query: "what is the diagnosis code for Bronchial Asthma"
SQL: SELECT diagnosis_code FROM DiagnosesCatalog WHERE diagnosis_name LIKE '%Bronchial Asthma%'
(Note: General data, no user filter)

**BAD EXAMPLES (DO NOT DO THIS):**
Query: "update price of heater to 2900"
BAD SQL: UPDATE orders SET price = 2900 WHERE user_id = {record_id}
(WRONG: This will update ALL orders for the user, not just the heater)

Query: "update price of heater to 2900"
GOOD SQL: UPDATE orders SET price = 2900 WHERE user_id = {record_id} AND product_name = 'heater'
(CORRECT: Includes product_name filter to update only the specific product)

Query: "price of keyboard"
BAD SQL: SELECT price FROM orders WHERE product_name = 'Keyboard' AND order_date = '2023-11-25' AND user_id = {record_id}
(WRONG: Don't add conditions for columns that might not exist - use simpler query)

Query: "price of keyboard"
GOOD SQL: SELECT price FROM orders WHERE user_id = {record_id}
(CORRECT: Use simple query with just user_id filter for SELECT queries)
"""
        
        prompt = f"""You are a SQL query generator for MySQL. Convert natural language to SQL.

DATABASE SCHEMA:
{schema_context}

{user_context}

CRITICAL RULES - FOLLOW EXACTLY:
1. Generate ONLY ONE SQL statement - no semicolons, no multiple queries
2. **MOST IMPORTANT**: Use ONLY column names that exist in the schema above - DO NOT invent or guess column names
3. **MOST IMPORTANT**: If a column doesn't exist in the schema, DO NOT use it - use simpler query instead
4. **PREFER SIMPLER QUERIES**: Use only user_id filter instead of multiple conditions if you're unsure about column names
5. Use EXACT table and column names from the schema above (case-sensitive)
6. Use proper SQL syntax for MySQL
7. Return ONLY the SQL query, no explanation, no markdown, no code blocks
8. DO NOT chain multiple SQL statements
9. DO NOT use semicolons
10. Generate ONE query that accomplishes the task

COLUMN VALIDATION - CRITICAL:
- **BEFORE using any column name, check if it exists in the schema above**
- **If a column doesn't exist, DO NOT use it - use simpler query with just user_id filter**
- **Example**: If "order_date" doesn't exist, use: SELECT price FROM orders WHERE user_id = {record_id} instead of SELECT price FROM orders WHERE product_name = 'Keyboard' AND order_date = '2023-11-25' AND user_id = {record_id}
- **When in doubt, use simpler query**: Just filter by user_id and select the requested column

QUERY SIMPLICITY RULES:
- **Prefer simple queries over complex ones**
- **Use only user_id filter if you're unsure about other column names**
- **Don't add multiple WHERE conditions if you're not 100% sure all columns exist**
- **Example of GOOD query**: SELECT price FROM orders WHERE user_id = {record_id}
- **Example of BAD query**: SELECT price FROM orders WHERE product_name = 'Keyboard' AND order_date = '2023-11-25' AND user_id = {record_id} (if order_date doesn't exist)

{filtering_rules}

OPERATION TYPE DETECTION:
- "update", "change", "set", "modify", "edit" → UPDATE statement
- "add", "create", "insert" → INSERT statement
- "delete", "remove" → DELETE statement
- "retrieve", "get", "show", "what is", "find" → SELECT statement

USER QUERY: {natural_query}

SQL:"""
        
        print(f"[LLM] Sending prompt to OpenAI...")
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        sql = response.choices[0].message.content.strip()
        sql = sql.replace('```sql', '').replace('```', '').strip()
        sql = sql.rstrip(';').strip()
        
        if ';' in sql:
            print(f"[LLM] ⚠️  Multiple statements detected, taking only first statement")
            sql = sql.split(';')[0].strip()
        
        # Post-processing: Ensure user filter exists for personal queries
        if validated_user and record_id and id_field_name:
            sql = self._ensure_user_filter(sql, natural_query, id_field_name, record_id, is_write)
        
        # Post-processing: Ensure product filter exists for UPDATE queries with product names
        if is_write and validated_user:
            sql = self._ensure_product_filter(sql, natural_query, validated_user)
        
        # Post-processing: Validate columns exist and simplify query if needed
        sql = self._validate_and_simplify_query(sql, validated_user, record_id, id_field_name, natural_query, is_write)
        
        print(f"\n[LLM] ✅ SQL Generated:")
        print(f"[LLM] {sql}")
        print(f"[LLM] Operation type: {'WRITE' if is_write else 'READ'}")
        print("="*80 + "\n")
        
        return sql, is_write
    
    def _ensure_user_filter(self, sql: str, natural_query: str, id_field_name: str, record_id: Any, is_write: bool) -> str:
        """Ensure user ID filter exists for personal queries"""
        query_lower = natural_query.lower()
        sql_upper = sql.upper()
        
        # Check if filter already exists
        pattern = rf"{re.escape(id_field_name)}\s*=\s*{re.escape(str(record_id))}"
        has_user_filter = re.search(pattern, sql, re.IGNORECASE) is not None
        
        if has_user_filter:
            return sql
        
        # Check if this is a general query
        general_keywords = ['diagnosis', 'treatment protocol', 'catalog', 'code for', 'lookup']
        is_general = any(keyword in query_lower for keyword in general_keywords)
        
        if is_general:
            print(f"[LLM] General query detected - skipping user filter")
            return sql
        
        # For write operations, always add user filter
        if is_write:
            if 'WHERE' not in sql_upper:
                if 'SET' in sql_upper:
                    sql = sql + f" WHERE {id_field_name} = {record_id}"
                    print(f"[LLM] ⚠️  Added user filter for UPDATE")
                elif sql_upper.strip().startswith('DELETE'):
                    table_match = re.search(r'DELETE\s+FROM\s+(\w+)', sql_upper, re.IGNORECASE)
                    if table_match:
                        table_name = table_match.group(1)
                        sql = f"DELETE FROM {table_name} WHERE {id_field_name} = {record_id}"
                        print(f"[LLM] ⚠️  Added user filter for DELETE")
            else:
                sql = sql + f" AND {id_field_name} = {record_id}"
                print(f"[LLM] ⚠️  Added user filter with AND")
        
        return sql
    
    def _ensure_product_filter(self, sql: str, natural_query: str, validated_user: Dict) -> str:
        """Ensure product name filter exists for UPDATE queries that mention a product"""
        sql_upper = sql.upper()
        
        # Only process UPDATE queries
        if not sql_upper.strip().startswith('UPDATE'):
            return sql
        
        # Extract table name from UPDATE statement
        table_match = re.search(r'UPDATE\s+(\w+)', sql_upper, re.IGNORECASE)
        if not table_match:
            return sql
        
        table_name = table_match.group(1)
        
        # Check if table exists in schema
        if table_name.lower() not in [t.lower() for t in self.schema.schema_cache.keys()]:
            return sql
        
        # Get actual table name (case-sensitive match)
        actual_table = None
        for t in self.schema.schema_cache.keys():
            if t.lower() == table_name.lower():
                actual_table = t
                break
        
        if not actual_table:
            return sql
        
        # Get table columns
        table_columns = [col.lower() for col in self.schema.schema_cache[actual_table]['columns']]
        
        # Find product-related columns (product_name, product, item_name, name)
        product_columns = []
        for col in table_columns:
            if any(keyword in col for keyword in ['product', 'item', 'name']):
                # Get actual column name (case-sensitive)
                for actual_col in self.schema.schema_cache[actual_table]['columns']:
                    if actual_col.lower() == col:
                        product_columns.append(actual_col)
                        break
        
        if not product_columns:
            # No product columns found, skip
            return sql
        
        # Use first product column (prefer product_name)
        product_column = None
        for col in product_columns:
            if 'product_name' in col.lower() or 'product' in col.lower():
                product_column = col
                break
        if not product_column:
            product_column = product_columns[0]
        
        # Check if product filter already exists
        product_pattern = rf"\b{re.escape(product_column)}\s*=\s*['\"]?[\w\s]+['\"]?"
        has_product_filter = re.search(product_pattern, sql, re.IGNORECASE) is not None
        
        if has_product_filter:
            return sql
        
        # Extract product name from natural query
        # Patterns: "update price of X", "update X price", "change X", "modify X", etc.
        query_lower = natural_query.lower()
        product_name = None
        
        # Common patterns for product name extraction
        patterns = [
            # Pattern 1: "update price of X to Y" or "update the price of X to Y"
            r'(?:update|change|modify|set)\s+(?:the\s+)?price\s+of\s+(?:the\s+)?([a-z0-9\s]+?)(?:\s+to\s+\d+|$)',
            # Pattern 2: "update X price to Y" or "update X price"
            r'(?:update|change|modify|set)\s+(?:the\s+)?([a-z0-9\s]+?)\s+price(?:\s+to\s+\d+|$)',
            # Pattern 3: "update X to Y" (if X is before "to" and Y is a number)
            r'(?:update|change|modify|set)\s+([a-z0-9\s]+?)\s+to\s+\d+',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, query_lower)
            if match:
                product_name = match.group(1).strip()
                # Clean up product name (remove extra words)
                words = product_name.split()
                # Remove common stop words
                stop_words = ['the', 'of', 'a', 'an', 'price']
                product_name = ' '.join([w for w in words if w.lower() not in stop_words])
                if product_name:
                    break
        
        # If product name found, add filter to WHERE clause
        if product_name:
            # Remove common words that might be extracted as product names
            skip_words = ['price', 'the', 'of', 'to', 'update', 'change', 'modify', 'set', 'my', 'me']
            if product_name.lower() in skip_words:
                return sql
            
            # Use LIKE for case-insensitive matching (handles variations in product names)
            # Escape single quotes in product name
            product_name_escaped = product_name.replace("'", "''")
            
            # Check if WHERE clause exists
            if 'WHERE' not in sql_upper:
                # Add WHERE clause with product filter using LIKE
                sql = sql + f" WHERE LOWER({product_column}) LIKE LOWER('%{product_name_escaped}%')"
                print(f"[LLM] ⚠️  Added product filter for UPDATE: {product_column} LIKE '%{product_name}%'")
            else:
                # Add product filter to existing WHERE clause
                # Check if it ends with user_id filter, add before it
                user_id = validated_user.get('user_id')
                id_field = validated_user.get('id_field') or 'user_id'
                
                # Add product filter with AND
                # Insert before user_id filter if it exists, otherwise append
                where_match = re.search(r'WHERE\s+(.+?)(?:\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT|$)', sql, re.IGNORECASE | re.DOTALL)
                if where_match:
                    where_clause = where_match.group(1)
                    # Check if user_id filter exists
                    if f"{id_field} = {user_id}" in where_clause:
                        # Insert product filter before user_id filter
                        sql = re.sub(
                            rf'({id_field}\s*=\s*{user_id})',
                            f"LOWER({product_column}) LIKE LOWER('%{product_name_escaped}%') AND \\1",
                            sql,
                            flags=re.IGNORECASE
                        )
                    else:
                        # Add product filter with AND
                        sql = sql + f" AND LOWER({product_column}) LIKE LOWER('%{product_name_escaped}%')"
                    print(f"[LLM] ⚠️  Added product filter to WHERE clause: {product_column} LIKE '%{product_name}%'")
        
        return sql
    
    def _validate_and_simplify_query(self, sql: str, validated_user: Dict, record_id: Any, id_field_name: str, natural_query: str, is_write: bool) -> str:
        """
        Validate columns exist in schema and simplify query if needed
        If invalid columns found, simplify to just use user_id filter
        """
        
        sql_upper = sql.upper()
        
        # Extract table name from SQL
        table_match = None
        if sql_upper.startswith('SELECT'):
            # SELECT columns FROM table
            from_match = re.search(r'FROM\s+(\w+)', sql_upper, re.IGNORECASE)
            if from_match:
                table_match = from_match.group(1)
        elif sql_upper.startswith('UPDATE'):
            # UPDATE table SET ...
            update_match = re.search(r'UPDATE\s+(\w+)', sql_upper, re.IGNORECASE)
            if update_match:
                table_match = update_match.group(1)
        elif sql_upper.startswith('DELETE'):
            # DELETE FROM table
            delete_match = re.search(r'DELETE\s+FROM\s+(\w+)', sql_upper, re.IGNORECASE)
            if delete_match:
                table_match = delete_match.group(1)
        
        if not table_match:
            return sql
        
        # Check if table exists in schema
        if table_match.lower() not in [t.lower() for t in self.schema.schema_cache.keys()]:
            print(f"[VALIDATION] ⚠️  Table {table_match} not found in schema - keeping original query")
            return sql
        
        # Get table columns from schema (case-insensitive match)
        table_name = None
        for t in self.schema.schema_cache.keys():
            if t.lower() == table_match.lower():
                table_name = t
                break
        
        if not table_name:
            return sql
        
        table_columns = [col.lower() for col in self.schema.schema_cache[table_name]['columns']]
        
        # Extract columns used in SQL (in SELECT, WHERE, SET clauses)
        columns_in_query = []
        
        # Extract SELECT columns
        if sql_upper.startswith('SELECT'):
            select_match = re.search(r'SELECT\s+(.+?)\s+FROM', sql, re.IGNORECASE | re.DOTALL)
            if select_match:
                select_clause = select_match.group(1)
                # Extract column names (handle * and column names)
                if '*' not in select_clause:
                    # Extract column names (simple pattern - can be improved)
                    col_pattern = r'\b(\w+)\b'
                    select_cols = re.findall(col_pattern, select_clause)
                    columns_in_query.extend([c.lower() for c in select_cols])
        
        # Extract WHERE clause columns
        where_match = re.search(r'WHERE\s+(.+?)(?:\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT|$)', sql, re.IGNORECASE | re.DOTALL)
        if where_match:
            where_clause = where_match.group(1)
            # Extract column names from WHERE clause (before =, <, >, LIKE, etc.)
            where_col_pattern = r'\b(\w+)\s*(?:=|!=|<>|<|>|<=|>=|LIKE|IN|NOT\s+IN)\s*'
            where_cols = re.findall(where_col_pattern, where_clause, re.IGNORECASE)
            columns_in_query.extend([c.lower() for c in where_cols])
        
        # Extract SET clause columns (for UPDATE)
        if sql_upper.startswith('UPDATE'):
            set_match = re.search(r'SET\s+(.+?)(?:\s+WHERE|$)', sql, re.IGNORECASE | re.DOTALL)
            if set_match:
                set_clause = set_match.group(1)
                # Extract column names from SET clause (before =)
                set_col_pattern = r'\b(\w+)\s*=\s*'
                set_cols = re.findall(set_col_pattern, set_clause, re.IGNORECASE)
                columns_in_query.extend([c.lower() for c in set_cols])
        
        # Check if any columns don't exist in schema
        invalid_columns = []
        for col in columns_in_query:
            # Skip keywords and functions
            if col.lower() in ['and', 'or', 'not', 'null', 'is', 'in', 'like', 'where', 'order', 'group', 'by', 'limit', 'count', 'sum', 'avg', 'max', 'min']:
                continue
            # Skip ID field (it's validated)
            if col.lower() == id_field_name.lower() if id_field_name else False:
                continue
            # Check if column exists
            if col.lower() not in table_columns:
                invalid_columns.append(col)
        
        # If invalid columns found, simplify query to just use user_id filter
        if invalid_columns:
            print(f"[VALIDATION] ⚠️  Invalid columns found: {invalid_columns}")
            print(f"[VALIDATION] ⚠️  Simplifying query to use only user_id filter")
            
            # Simplify query: keep only user_id filter and requested column (if it exists)
            if validated_user and record_id and id_field_name:
                # For SELECT queries, simplify to just user_id filter
                if sql_upper.startswith('SELECT'):
                    # Extract requested column from original SELECT clause (if valid)
                    requested_col = '*'
                    select_match = re.search(r'SELECT\s+(.+?)\s+FROM', sql, re.IGNORECASE | re.DOTALL)
                    if select_match:
                        select_clause = select_match.group(1).strip()
                        # Check if SELECT clause has valid columns
                        if '*' in select_clause:
                            requested_col = '*'
                        else:
                            # Extract column names and filter to only valid ones
                            col_pattern = r'\b(\w+)\b'
                            select_cols = re.findall(col_pattern, select_clause)
                            valid_cols = [c for c in select_cols if c.lower() in table_columns]
                            
                            if valid_cols:
                                # Use first valid column or all valid columns
                                requested_col = ', '.join(valid_cols[:5])  # Limit to 5 columns
                            else:
                                # No valid columns found, use * or try to infer from natural query
                                if 'price' in natural_query.lower() and 'price' in table_columns:
                                    requested_col = 'price'
                                elif 'email' in natural_query.lower() and 'email' in table_columns:
                                    requested_col = 'email'
                                elif 'phone' in natural_query.lower() and 'phone' in table_columns:
                                    requested_col = 'phone'
                                else:
                                    requested_col = '*'
                    
                    # Build simplified query
                    sql = f"SELECT {requested_col} FROM {table_name} WHERE {id_field_name} = {record_id}"
                    print(f"[VALIDATION] ✅ Simplified query: {sql}")
                # For UPDATE queries, keep SET clause but simplify WHERE to just user_id
                elif sql_upper.startswith('UPDATE'):
                    # Extract SET clause
                    set_match = re.search(r'SET\s+(.+?)(?:\s+WHERE|$)', sql, re.IGNORECASE | re.DOTALL)
                    if set_match:
                        set_clause = set_match.group(1)
                        # Filter SET clause to only include valid columns
                        set_parts = set_clause.split(',')
                        valid_set_parts = []
                        for part in set_parts:
                            part = part.strip()
                            col_match = re.match(r'(\w+)\s*=', part, re.IGNORECASE)
                            if col_match:
                                col_name = col_match.group(1).lower()
                                if col_name in table_columns:
                                    valid_set_parts.append(part)
                        
                        if valid_set_parts:
                            sql = f"UPDATE {table_name} SET {', '.join(valid_set_parts)} WHERE {id_field_name} = {record_id}"
                            print(f"[VALIDATION] ✅ Simplified UPDATE query: {sql}")
                # For DELETE queries, simplify to just user_id filter
                elif sql_upper.startswith('DELETE'):
                    sql = f"DELETE FROM {table_name} WHERE {id_field_name} = {record_id}"
                    print(f"[VALIDATION] ✅ Simplified DELETE query: {sql}")
        
        return sql
    
    def _is_write_operation(self, query: str) -> bool:
        """Detect if query is a write operation"""
        query_lower = query.lower().strip()
        
        read_keywords = ['retrieve', 'get', 'show', 'display', 'find', 'fetch', 'what is', 'what are', 'tell me', 'give me', 'list']
        
        if any(keyword in query_lower for keyword in read_keywords):
            return False
        
        write_keywords = ['update', 'change', 'set', 'modify', 'edit', 'insert', 'add', 'create', 'delete', 'remove']
        
        return any(keyword in query_lower for keyword in write_keywords)
    
    def _build_schema_context(self) -> str:
        """Build schema description for LLM"""
        context = []
        for table, info in self.schema.schema_cache.items():
            cols = ', '.join(info['columns'])
            context.append(f"Table: {table}\nColumns: {cols}")
            
            col_details = []
            for col_info in info['column_details']:
                col_name = col_info['COLUMN_NAME']
                col_type = col_info['DATA_TYPE']
                col_details.append(f"  - {col_name} ({col_type})")
            if col_details:
                context.append('\n'.join(col_details))
            
            if 'foreign_keys' in info:
                for fk in info['foreign_keys']:
                    context.append(f"  FK: {fk['column']} -> {fk['references']}")
        
        return '\n\n'.join(context)


# ============================================================================
# 8. RESPONSE FORMATTER
# ============================================================================

class ResponseFormatter:
    def __init__(self, config: DatabaseConfig):
        self.client = OpenAI(api_key=config.openai_api_key)
    
    def format_to_nlp(self, query: str, results: Any) -> str:
        """Format database results to natural language"""
        print("\n" + "="*80)
        print("NLP RESPONSE FORMATTING")
        print("="*80)
        print(f"Original Query: {query}")
        
        # Handle write operation results
        if isinstance(results, dict) and 'success' in results:
            if results['success']:
                rows = results.get('rows_affected', 0)
                if rows == 0:
                    response = "No matching records found to update. The update operation completed, but no records matched the specified criteria."
                else:
                    response = f"Successfully updated {rows} record(s)."
                print(f"[NLP] Write operation response: {response}")
                print("="*80 + "\n")
                return response
            else:
                error = results.get('error', 'Unknown error')
                response = f"Update failed: {error}"
                print(f"[NLP] Error response: {response}")
                print("="*80 + "\n")
                return response
        
        # Handle read operation results
        if not results:
            print(f"[NLP] No results found")
            print("="*80 + "\n")
            return "No records found."
        
        serialized = []
        for row in results:
            serialized.append({k: serialize_result(v) for k, v in row.items()})
        
        print(f"[NLP] Results to format: {len(serialized)} records")
        
        prompt = f"""You are a data formatter. Convert database query results into natural language.

USER'S QUESTION: {query}

DATABASE RESULTS:
{json.dumps(serialized, indent=2)}

RULES:
1. Return the requested data in natural language
2. Be concise (1-2 sentences)
3. Include actual values from the results
4. NO greetings, NO questions, NO follow-ups
5. Just state the facts

Answer:"""
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        nlp_answer = response.choices[0].message.content.strip()
        
        print(f"[NLP] ✅ Formatted response: {nlp_answer}")
        print("="*80 + "\n")
        
        return nlp_answer


# ============================================================================
# 9. SESSION MANAGER
# ============================================================================

class SessionManager:
    def __init__(self):
        self.sessions = {}
        print("\n[SESSION] Session Manager initialized")
    
    def create_session(self, conversation_id: str, user_data: Dict):
        self.sessions[conversation_id] = user_data
        print(f"\n[SESSION] Created session: {conversation_id}")
        print(f"[SESSION] User ID: {user_data.get('user_id')}")
        print(f"[SESSION] Table: {user_data.get('table')}")
    
    def get_session(self, conversation_id: str) -> Optional[Dict]:
        session = self.sessions.get(conversation_id)
        if session:
            print(f"\n[SESSION] Retrieved session: {conversation_id}")
            print(f"[SESSION] User ID: {session.get('user_id')}")
        else:
            print(f"\n[SESSION] No session found for: {conversation_id}")
        return session
    
    def is_validated(self, conversation_id: str) -> bool:
        return conversation_id in self.sessions


# ============================================================================
# 10. MAIN SQL SERVER (OPTIMIZED)
# ============================================================================

class SQLMCPServer:
    def __init__(self):
        self.config = DatabaseConfig()
        self.db = DatabaseConnection(self.config)
        self.schema = None
        self.table_selector = None
        self.validator = None
        self.query_gen = None
        self.sql_validator = None
        self.response_formatter = None
        self.session_manager = SessionManager()
        
    def initialize(self):
        print("\n" + "="*80)
        print("INITIALIZING SQL SERVER")
        print("="*80)
        
        if not self.db.connect():
            raise Exception("Failed to connect to database")
        
        self.schema = SchemaDiscovery(self.db)
        self.schema.build_full_schema()
        
        self.table_selector = LLMTableSelector(self.config, self.schema)
        self.validator = UserValidator(self.db, self.schema, self.table_selector)
        self.query_gen = QueryGenerator(self.config, self.schema)
        self.sql_validator = SQLValidator(self.schema)
        self.response_formatter = ResponseFormatter(self.config)
        
        print("\n✅ SQL Server initialized and ready!")
        print("="*80 + "\n")
    
    def handle_query(self, user_query: str) -> Dict:
        """Handle both read and write queries"""
        print("\n" + "="*80)
        print("HANDLING USER QUERY")
        print("="*80)
        print(f"Query: {user_query}")
        
        if not self.validator.is_validated():
            error = 'Session expired or user not validated'
            print(f"[QUERY] ❌ {error}")
            print("="*80 + "\n")
            return {'status': 'error', 'message': error}

        validated_user = self.validator.validated_user
        user_id = validated_user.get('user_id')
        record_table = validated_user.get('table')
        print(f"[QUERY] Record ID: {user_id}")
        print(f"[QUERY] Record Table: {record_table}")
        
        try:
            sql, is_write = self.query_gen.generate_sql(user_query, validated_user)
            
            print(f"\n[QUERY] Generated SQL: {sql}")
            print(f"[QUERY] Operation Type: {'WRITE' if is_write else 'READ'}")
            
            is_valid, msg = self.sql_validator.validate_query(sql, validated_user)
            
            if not is_valid:
                print(f"[QUERY] ❌ Query validation failed: {msg}")
                print("="*80 + "\n")
                return {'status': 'error', 'message': f'Invalid query: {msg}'}
            
            print(f"[QUERY] ✅ SQL Query Validated")
            
            results = self.db.execute_query(sql, is_write=is_write)
            
            # Fallback: If query returns 0 rows and has multiple WHERE conditions, try simpler query
            count = 0
            if isinstance(results, list):
                count = len(results)
            elif isinstance(results, dict):
                count = results.get('rows_affected', 0)
            
            # If 0 rows and SELECT query with multiple WHERE conditions, try simpler query
            if count == 0 and not is_write and validated_user and user_id:
                sql_upper = sql.upper()
                id_field = validated_user.get('id_field') or 'user_id'
                
                # Check if query has multiple WHERE conditions (more than just user_id)
                where_match = re.search(r'WHERE\s+(.+?)(?:\s+ORDER\s+BY|\s+GROUP\s+BY|\s+LIMIT|$)', sql, re.IGNORECASE | re.DOTALL)
                if where_match:
                    where_clause = where_match.group(1)
                    # Count AND/OR operators to see if there are multiple conditions
                    and_count = where_clause.upper().count(' AND ')
                    or_count = where_clause.upper().count(' OR ')
                    
                    # If multiple conditions, try simpler query with just user_id
                    if and_count > 0 or or_count > 0:
                        print(f"[QUERY] ⚠️  Query returned 0 rows with multiple conditions - trying simpler query with just {id_field} filter")
                        
                        # Extract table name
                        from_match = re.search(r'FROM\s+(\w+)', sql_upper, re.IGNORECASE)
                        if from_match:
                            table_name = from_match.group(1)
                            
                            # Extract SELECT columns (keep original columns if they exist)
                            select_match = re.search(r'SELECT\s+(.+?)\s+FROM', sql, re.IGNORECASE | re.DOTALL)
                            if select_match:
                                select_clause = select_match.group(1).strip()
                                # Build simpler query
                                simpler_sql = f"SELECT {select_clause} FROM {table_name} WHERE {id_field} = {user_id}"
                                print(f"[QUERY] Trying simpler query: {simpler_sql}")
                                
                                try:
                                    simpler_results = self.db.execute_query(simpler_sql, is_write=False)
                                    simpler_count = len(simpler_results) if isinstance(simpler_results, list) else 0
                                    
                                    if simpler_count > 0:
                                        print(f"[QUERY] ✅ Simpler query returned {simpler_count} row(s)")
                                        results = simpler_results
                                        sql = simpler_sql
                                        count = simpler_count
                                    else:
                                        print(f"[QUERY] ⚠️  Simpler query also returned 0 rows")
                                except Exception as e:
                                    print(f"[QUERY] ⚠️  Error with simpler query: {str(e)}")
            
            nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
            print(f"\n[QUERY] ✅ Final Response: {nlp_answer}")
            print("="*80 + "\n")
            
            try:
                if isinstance(results, list):
                    count = len(results)
                elif isinstance(results, dict):
                    count = results.get('rows_affected', 0)
                else:
                    count = 0
            except:
                count = 0
            
            return {
                'status': 'success',
                'answer': nlp_answer,
                'sql': sql,
                'count': count
            }
            
        except Exception as e:
            error = str(e)
            print(f"[QUERY] ❌ Error processing query: {error}")
            import traceback
            print(f"[QUERY] Traceback: {traceback.format_exc()}")
            print("="*80 + "\n")
            return {'status': 'error', 'message': error}
    
    def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
        """Validate user and create session"""
        result = self.validator.validate_user(identifier_type, identifier_value)
        
        if result:
            return {
                'status': 'validated',
                'message': 'User verified successfully',
                'user_id': result['user_id']
            }
        else:
            return {
                'status': 'failed',
                'message': 'User not found'
            }


# ============================================================================
# 11. FASTAPI SERVER
# ============================================================================

app = FastAPI()
server = SQLMCPServer()


@app.on_event("startup")
async def startup():
    print("\n" + "="*80)
    print("FASTAPI SERVER STARTING")
    print("="*80)
    server.initialize()
    print("="*80 + "\n")


class QueryRequest(BaseModel):
    query: Optional[str] = ""
    phone: Optional[str] = None
    session_id: str


@app.post("/query")
async def query_endpoint(data: QueryRequest):
    """Main query endpoint - handles both validation and queries"""
    print("\n" + "="*80)
    print("API REQUEST RECEIVED")
    print("="*80)
    print(f"Session ID: {data.session_id}")
    print(f"Phone: {data.phone if data.phone else 'Not provided'}")
    print(f"Query: {data.query if data.query else 'Not provided'}")
    print("="*80)
    
    conv_id = data.session_id
    session = server.session_manager.get_session(conv_id)

    # If no session exists, validate user first
    if not session:
        print("\n[API] No existing session found - validation required")
        
        if not data.phone:
            response = {"answer": "Please provide your phone number to continue."}
            print(f"[API] Response: {response}")
            return response
        
        print(f"[API] Validating user with phone: {data.phone}")
        
        user = server.validator.validate_user('phone', data.phone)
        if not user:
            response = {"answer": "Invalid phone number. Please try again."}
            print(f"[API] Response: {response}")
            return response
        
        server.session_manager.create_session(conv_id, user)
        server.validator.validated_user = user
        
        print(f"[API] User validated and session created")
        
        if not data.query or not data.query.strip():
            response = {"answer": "Account verified successfully. How can I help you?"}
            print(f"[API] Response: {response}")
            return response
    else:
        print(f"[API] Restoring existing session")
        server.validator.validated_user = session
    
    if not data.query or not data.query.strip():
        response = {"answer": "How can I help you today?"}
        print(f"[API] Response: {response}")
        return response
    
    print(f"\n[API] ===== PROCESSING QUERY START =====")
    
    try:
        query_response = server.handle_query(data.query.strip())
        
        print(f"[API] ===== PROCESSING QUERY END =====")
        print(f"[API] Query response status: {query_response.get('status')}")
        
        final_response = {
            "answer": query_response.get('answer', query_response.get('message', 'Error processing query'))
        }
        
    except Exception as e:
        print(f"[API] ❌ Exception in query processing: {str(e)}")
        import traceback
        print(f"[API] Traceback: {traceback.format_exc()}")
        final_response = {"answer": f"Error: {str(e)}"}
    
    print(f"\n[API] Final Response: {final_response}")
    print("="*80 + "\n")
    
    return final_response


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)