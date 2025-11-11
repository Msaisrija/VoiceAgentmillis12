

# import os
# from dotenv import load_dotenv
# import pymysql
# from pymysql import cursors
# from typing import Dict, List, Optional, Any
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
#     if isinstance(obj, decimal.Decimal):
#         return float(obj)
#     if isinstance(obj, (datetime.date, datetime.datetime)):
#         return obj.isoformat()
#     return obj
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
#             raise ValueError(f"Missing: {', '.join(missing)}")


# # ============================================================================
# # 2. DATABASE CONNECTION
# # ============================================================================

# class DatabaseConnection:
#     def __init__(self, config: DatabaseConfig):
#         self.config = config
#         self.connection = None
        
#     def connect(self):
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
#                 autocommit=True
#             )
#             print(f"✅ Connected to MySQL")
#             return True
#         except Exception as e:
#             print(f"❌ Connection failed: {e}")
#             return False
    
#     def ensure_connection(self):
#         try:
#             if not self.connection or not self.connection.open:
#                 return self.connect()
#             self.connection.ping(reconnect=True)
#             return True
#         except:
#             return self.connect()
    
#     def execute_query(self, query: str, params: tuple = None):
#         self.ensure_connection()
#         with self.connection.cursor() as cursor:
#             cursor.execute(query, params)
#             return cursor.fetchall()
# # ============================================================================
# # 3. SCHEMA DISCOVERY
# # ============================================================================

# class SchemaDiscovery:
#     def __init__(self, db_connection: DatabaseConnection):
#         self.db = db_connection
#         self.schema_cache = {}
        
#     def discover_all_tables(self) -> List[str]:
#         """Get all table names"""
#         query = """
#             SELECT TABLE_NAME 
#             FROM INFORMATION_SCHEMA.TABLES 
#             WHERE TABLE_SCHEMA = DATABASE()
#             AND TABLE_TYPE = 'BASE TABLE'
#         """
#         tables = self.db.execute_query(query)
#         table_names = [t['TABLE_NAME'] for t in tables]
#         print(f"📊 Discovered {len(table_names)} tables: {table_names}")
#         return table_names
    
#     def discover_columns(self, table_name: str) -> List[Dict]:
#         """Get all columns for a table"""
#         query = """
#             SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY
#             FROM INFORMATION_SCHEMA.COLUMNS
#             WHERE TABLE_SCHEMA = DATABASE()
#             AND TABLE_NAME = %s
#             ORDER BY ORDINAL_POSITION
#         """
#         columns = self.db.execute_query(query, (table_name,))
#         return columns
    
#     def discover_foreign_keys(self) -> List[Dict]:
#         """Get foreign key relationships"""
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
#         return self.db.execute_query(query)
    
#     def build_full_schema(self) -> Dict:
#         """Build complete schema metadata"""
#         print("🔍 Discovering schema...")
        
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
#         print(f"✅ Schema discovery complete!")
#         return schema
    
#     def find_user_tables(self) -> Dict[str, str]:
#         """Find tables with user-related columns"""
#         user_columns = ['user_id', 'userid', 'customer_id', 'customerid', 'user_name', 'username']
#         user_tables = {}
        
#         for table, info in self.schema_cache.items():
#             for col in info['columns']:
#                 if col.lower() in user_columns:
#                     user_tables[table] = col
#                     break
        
#         print(f"👤 User-related tables: {user_tables}")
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
#         """Validate user by ID, name, phone, or other identifier"""
#         print(f"🔐 Validating user: {identifier_type}={identifier_value}")
        
#         # Find user table (common names)
#         user_tables = ['users', 'customers', 'accounts', 'user']
        
#         for table in user_tables:
#             if table in self.schema.schema_cache:
#                 columns = self.schema.schema_cache[table]['columns']
                
#                 # Build WHERE clause based on identifier type
#                 if identifier_type.lower() in ['phone', 'phone_number', 'mobile']:
#                     col = next((c for c in columns if 'phone' in c.lower() or 'mobile' in c.lower()), None)
#                 elif identifier_type.lower() in ['id', 'user_id']:
#                     col = next((c for c in columns if 'id' in c.lower()), None)
#                 elif identifier_type.lower() in ['name', 'username']:
#                     col = next((c for c in columns if 'name' in c.lower()), None)
#                 elif identifier_type.lower() in ['email']:
#                     col = next((c for c in columns if 'email' in c.lower()), None)
#                 else:
#                     col = columns[0]  # fallback to first column
                
#                 if col:
#                     query = f"SELECT * FROM {table} WHERE {col} = %s LIMIT 1"
#                     result = self.db.execute_query(query, (identifier_value,))
                    
#                     if result:
#                         # Extract user_id from the result
#                         user_id = result[0].get('id') or result[0].get('user_id') or result[0].get('customer_id')
                        
#                         self.validated_user = {
#                             'user_id': user_id,
#                             'table': table,
#                             'data': result[0]
#                         }
#                         print(f"✅ User validated: {self.validated_user}")
#                         return self.validated_user
        
#         print(f"❌ User not found")
#         return None
#     def is_validated(self) -> bool:
#             return self.validated_user is not None


# # ============================================================================
# # 5. SQL QUERY VALIDATOR
# # ============================================================================

# class SQLValidator:
#     def __init__(self, schema: SchemaDiscovery):
#         self.schema = schema
#         self.blocked_keywords = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'TRUNCATE', 'GRANT', 'REVOKE']
    
#     def validate_query(self, sql: str, user_id: Any) -> tuple[bool, str]:
#         """Validate SQL query for safety"""
#         sql_upper = sql.upper()
        
#         # Check for blocked keywords
#         for keyword in self.blocked_keywords:
#             if keyword in sql_upper:
#                 return False, f"❌ Blocked keyword: {keyword}"
        
#         # Must be SELECT
#         if not sql_upper.strip().startswith('SELECT'):
#             return False, "❌ Only SELECT queries allowed"
        
#         # Parse SQL
#         parsed = sqlparse.parse(sql)[0]
        
#         # Extract table names
#         tables = self._extract_tables(parsed)
        
#         # Validate tables exist
#         for table in tables:
#             if table not in self.schema.schema_cache:
#                 return False, f"❌ Unknown table: {table}"
        
#         # Extract columns (basic check)
#         # Note: Full column validation would require more complex parsing
        
#         # Check if user filter exists
#         if not self._has_user_filter(sql, user_id):
#             return False, "❌ Missing user filter (user_id restriction required)"
        
#         return True, "✅ Query validated"
    
#     def _extract_tables(self, parsed) -> List[str]:
#         """Extract table names from parsed SQL"""
#         tables = []
#         from_seen = False
        
#         for token in parsed.tokens:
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
    
#     def _has_user_filter(self, sql: str, user_id: Any) -> bool:
#         pattern = f"user_id\\s*=\\s*{user_id}"
#         return re.search(pattern, sql, re.IGNORECASE) is not None

# # ============================================================================
# # 6. LLM QUERY GENERATOR
# # ============================================================================

# class QueryGenerator:
#     def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
#         self.client = OpenAI(api_key=config.openai_api_key)
#         self.schema = schema
    
#     def generate_sql(self, natural_query: str, user_id: Any) -> str:
#         """Generate SQL from natural language using LLM"""
#         print(f"🤖 Generating SQL for: {natural_query}")
        
#         # Build schema context
#         schema_context = self._build_schema_context()
        
#         prompt = f"""You are a SQL query generator. Convert natural language to SQL.

# DATABASE SCHEMA:
# {schema_context}

# RULES:
# 1. Only generate SELECT queries
# 2. ALWAYS include WHERE user_id = {user_id}
# 3. Never use input user_id — use {user_id} only
# 4. Only use tables and columns from the schema above
# 5. Use proper SQL syntax for MySQL
# 6. Return ONLY the SQL query, no explanation
# 7. For queries about verifying identity, contact details, or account information, select the key user fields (e.g., name, email, phone) instead of returning a single column.


# USER QUERY: {natural_query}

# SQL:"""
        
#         response = self.client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0
#         )
        
#         sql = response.choices[0].message.content.strip()
#         sql = sql.replace('```sql', '').replace('```', '').strip()
        
#         print(f"📝 Generated SQL: {sql}")
#         return sql
    
#     def _build_schema_context(self) -> str:
#         """Build schema description for LLM"""
#         context = []
#         for table, info in self.schema.schema_cache.items():
#             cols = ', '.join(info['columns'])
#             context.append(f"Table: {table}\nColumns: {cols}")
#             if 'foreign_keys' in info:
#                 for fk in info['foreign_keys']:
#                     context.append(f"  FK: {fk['column']} -> {fk['references']}")
#         return '\n\n'.join(context)

# class ResponseFormatter:
#     def __init__(self, config: DatabaseConfig):
#         self.client = OpenAI(api_key=config.openai_api_key)
    
#     def format_to_nlp(self, query: str, results: List[Dict]) -> str:
#         if not results:
#             return "No records found."
        
#         serialized = []
#         for row in results:
#             serialized.append({k: serialize_result(v) for k, v in row.items()})
        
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
# WRONG: "Thank you, Mr. xxx. How can I assist you today?" (contains greeting and question)
# WRONG: "I have your email address ready, Mr. xxx." (acknowledgment without data)

# Question: "what is my phone number"
# Data: [{{"phone": "xxxxxxxx", "name": "Sai"}}]
# CORRECT: "Your phone number is xxxxxxxxx."
# WRONG: "I found your record." (no data included)
# WRONG: "Your phone number is xxxxxxxxx. How can I assist you?" (contains follow-up question)

# Question: "account details"
# Data: [{{"name": "Sai", "email": "sai@example.com", "phone": "9876543210"}}]
# CORRECT: "Name: Sai, Email: sai@example.com, Phone: 9876543210."
# WRONG: "I have your account details ready, Mr. Sai. How can I assist you further today?" (contains acknowledgment and question)

# Question: "show my order details"
# Data: [{{"order_id": 123, "amount": 99.99, "date": "2024-01-15"}}]
# CORRECT: "You have order #123 for $99.99 placed on January 15, 2024."
# WRONG: "Retrieving your order details now. You have order #123..." (contains acknowledgment)

# CRITICAL: You are a TOOL, not an AGENT. Return ONLY the data in natural language. No conversation, no questions, no greetings, no acknowledgments.

# Answer:"""
        
#         response = self.client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0
#         )
        
#         nlp_answer = response.choices[0].message.content.strip()
#         return nlp_answer
    




# class SessionManager:
#     def __init__(self):
#         # self.session_manager = SessionManager() 
#         self.sessions = {}
    
#     def create_session(self, conversation_id: str, user_data: Dict):
#         self.sessions[conversation_id] = user_data
    
#     def get_session(self, conversation_id: str) -> Optional[Dict]:
#         return self.sessions.get(conversation_id)
    
#     def is_validated(self, conversation_id: str) -> bool:
#         return conversation_id in self.sessions
# # ============================================================================
# # 7. MAIN MCP SERVER
# # ============================================================================

# class SQLMCPServer:
#     def __init__(self):
#         self.config = DatabaseConfig()
#         self.db = DatabaseConnection(self.config)
#         self.schema = None
#         self.validator = None
#         self.query_gen = None
#         self.sql_validator = None
#         self.response_formatter = None  # Add this
#         self.session_manager = SessionManager()  
        
#     def initialize(self):
#         print("🚀 Initializing...")
        
#         if not self.db.connect():
#             raise Exception("Failed to connect")
        
#         self.schema = SchemaDiscovery(self.db)
#         self.schema.build_full_schema()
        
#         self.validator = UserValidator(self.db, self.schema)
#         self.query_gen = QueryGenerator(self.config, self.schema)
#         self.sql_validator = SQLValidator(self.schema)
#         self.response_formatter = ResponseFormatter(self.config)  # Add this
        
#         print("✅ Ready!\n")
# #     def handle_validation(self, conversation_id: str, phone: str) -> str:
# #         """Handle user validation by phone"""
# #         user = self.validator.validate_by_phone(phone)
        
# #         if user:
# #             self.session_manager.create_session(conversation_id, user)
# #             return f"Thank you, I've found your account, {user['name']}! How can I help you today?"
# #         else:
# #             return "I couldn't find your record. Could you please confirm your phone number again?"
    
#     def handle_query(self, user_query: str) -> Dict:
#         if not self.validator.is_validated():
#             return {'status': 'error', 'message': 'Session expired'}

#         user_id = self.validator.validated_user['user_id']  # ← FROM SESSION ONLY
#         # user_id = self.validator.validated_user['user_id']
        
#         print(f"\n{'='*60}")
#         print(f"📋 USER QUERY: {user_query}")
#         print(f"{'='*60}")
        
#         try:
#             sql = self.query_gen.generate_sql(user_query, user_id)
#             print(f"🔍 EXECUTED SQL: {sql}")
            
#             is_valid, msg = self.sql_validator.validate_query(sql, user_id)
            
#             if not is_valid:
#                 print(f"❌ Query validation failed: {msg}")
#                 return {'status': 'error', 'message': 'Invalid query'}
            
#             print(f"✅ SQL Query Validated")
#             results = self.db.execute_query(sql)
#             print(f"📊 Database Results: {len(results)} record(s) found")
#             if results:
#                 print(f"📦 Result Data: {results}")
            
#             # Convert to NLP
#             nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
#             print(f"💬 LLM Generated Response: {nlp_answer}")
#             print(f"{'='*60}\n")
            
#             return {
#                 'status': 'success',
#                 'answer': nlp_answer,
#                 'sql': sql,
#                 'count': len(results)
#             }
#         except Exception as e:
#             print(f"❌ Error processing query: {str(e)}")
#             print(f"{'='*60}\n")
#             return {'status': 'error', 'message': str(e)}
        

#     def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
#         result = self.validator.validate_user(identifier_type, identifier_value)
        
#         if result:
#             return {
#                 'status': 'validated',
#                 'message': 'User verified successfully'
#             }
#         else:
#             return {
#                 'status': 'failed',
#                 'message': 'User not found'
#             }  


# # # ============================================================================
# # 8. EXAMPLE USAGE
# # ============================================================================
# # ============================================================================
# # 8. FASTAPI SERVER
# # ============================================================================

# app = FastAPI()
# server = SQLMCPServer()

# @app.on_event("startup")
# async def startup():
#     server.initialize()

# class QueryRequest(BaseModel):
#     query: str
#     phone: Optional[str] = None  # ← Changed from user_id to phone
#     session_id: str


# @app.post("/query")
# async def query_endpoint(data: QueryRequest):
#     conv_id = data.session_id
#     session = server.session_manager.get_session(conv_id)

#     # If no session exists, validate user first
#     if not session:
#         if not data.phone:
#             return {"answer": "Please provide your phone number to continue."}
        
#         # Validate using phone number
#         user = server.validator.validate_user('phone', data.phone)
#         if not user:
#             return {"answer": "Invalid phone number. Please try again."}
        
#         # Create session with validated user
#         server.session_manager.create_session(conv_id, user)
#         # Set validated user for query processing
#         server.validator.validated_user = user
#     else:
#         # Restore validated user from existing session
#         server.validator.validated_user = session
    
#     # Process the query (validation is done, session exists)
#     # If query is empty or just whitespace, return error
#     if not data.query or not data.query.strip():
#         return {"answer": "Please provide a query."}
    
#     response = server.handle_query(data.query.strip())
#     return {"answer": response.get('answer', response.get('message', 'Error'))}


# if __name__ == "__main__":
#     uvicorn.run(app, host="0.0.0.0", port=8003)


















































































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
                autocommit=False  # Changed to False for transaction support
            )
            print(f"[CONNECTION] ✅ Successfully connected to MySQL database: {self.config.db_name}")
            return True
        except Exception as e:
            print(f"[CONNECTION] ❌ Connection failed: {e}")
            return False
    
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
        print("\n" + "="*80)
        print("EXECUTING QUERY")
        print("="*80)
        print(f"Query Type: {'WRITE (DML)' if is_write else 'READ'}")
        print(f"SQL: {query}")
        if params:
            print(f"Parameters: {params}")
        print("="*80)
        
        self.ensure_connection()
        
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
                
                if is_write:
                    # For write operations, commit and return affected rows
                    self.connection.commit()
                    rows_affected = cursor.rowcount
                    print(f"[EXECUTE] ✅ Write operation successful")
                    print(f"[EXECUTE] Rows affected: {rows_affected}")
                    print("="*80 + "\n")
                    return {"success": True, "rows_affected": rows_affected}
                else:
                    # For read operations, fetch results
                    results = cursor.fetchall()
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
        print("\n[SCHEMA] Discovering all tables...")
        query = """
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
        """
        tables = self.db.execute_query(query)
        table_names = [t['TABLE_NAME'] for t in tables]
        print(f"[SCHEMA] 📊 Discovered {len(table_names)} tables: {table_names}")
        return table_names
    
    def discover_columns(self, table_name: str) -> List[Dict]:
        """Get all columns for a table"""
        print(f"[SCHEMA] Discovering columns for table: {table_name}")
        query = """
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY, COLUMN_DEFAULT
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """
        columns = self.db.execute_query(query, (table_name,))
        # print(f"[SCHEMA]   Found {len(columns)} columns: {[c['COLUMN_NAME'] for c in columns]}")
        return columns
    
    def discover_foreign_keys(self) -> List[Dict]:
        """Get foreign key relationships"""
        print("\n[SCHEMA] Discovering foreign key relationships...")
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
        # print(f"[SCHEMA] Found {len(fks)} foreign key relationships")
        for fk in fks:
            print(f"[SCHEMA]   {fk['TABLE_NAME']}.{fk['COLUMN_NAME']} → {fk['REFERENCED_TABLE_NAME']}.{fk['REFERENCED_COLUMN_NAME']}")
        return fks
    
    def build_full_schema(self) -> Dict:
        """Build complete schema metadata"""
        print("\n" + "="*80)
        print("BUILDING FULL SCHEMA")
        print("="*80)
        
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
        
        print("\n[SCHEMA] ✅ Schema discovery complete!")
        print("[SCHEMA] Schema Summary:")
        for table, info in schema.items():
            print(f"[SCHEMA]   Table: {table}")
            print(f"[SCHEMA]     Columns: {', '.join(info['columns'])}")
            if 'foreign_keys' in info:
                for fk in info['foreign_keys']:
                    print(f"[SCHEMA]     FK: {fk['column']} → {fk['references']}")
        print("="*80 + "\n")
        
        return schema
    
    def find_user_tables(self) -> Dict[str, str]:
        """Find tables with user-related columns"""
        print("\n[SCHEMA] Finding user-related tables...")
        user_columns = ['user_id', 'userid', 'customer_id', 'customerid', 'user_name', 'username']
        user_tables = {}
        
        for table, info in self.schema_cache.items():
            for col in info['columns']:
                if col.lower() in user_columns:
                    user_tables[table] = col
                    break
        
        print(f"[SCHEMA] 👤 User-related tables: {user_tables}")
        return user_tables


# ============================================================================
# 4. USER VALIDATION
# ============================================================================

class UserValidator:
    def __init__(self, db_connection: DatabaseConnection, schema: SchemaDiscovery):
        self.db = db_connection
        self.schema = schema
        self.validated_user = None
    
    def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
        """Validate user by ID, name, phone, or other identifier"""
        print("\n" + "="*80)
        print("USER VALIDATION")
        print("="*80)
        print(f"Identifier Type: {identifier_type}")
        print(f"Identifier Value: {identifier_value}")
        
        # Find user table (common names)
        user_tables = ['users', 'customers', 'accounts', 'user', 'customer', 'account']
        
        for table in user_tables:
            if table in self.schema.schema_cache:
                columns = self.schema.schema_cache[table]['columns']
                
                print(f"\n[VALIDATION] Checking table: {table}")
                print(f"[VALIDATION] Available columns: {columns}")
                
                # Build WHERE clause based on identifier type
                col = None
                if identifier_type.lower() in ['phone', 'phone_number', 'mobile']:
                    col = next((c for c in columns if 'phone' in c.lower() or 'mobile' in c.lower()), None)
                elif identifier_type.lower() in ['id', 'user_id']:
                    col = next((c for c in columns if 'id' in c.lower()), None)
                elif identifier_type.lower() in ['name', 'username']:
                    col = next((c for c in columns if 'name' in c.lower()), None)
                elif identifier_type.lower() in ['email']:
                    col = next((c for c in columns if 'email' in c.lower()), None)
                else:
                    col = columns[0]  # fallback to first column
                
                if col:
                    print(f"[VALIDATION] Matched column: {col}")
                    query = f"SELECT * FROM {table} WHERE {col} = %s LIMIT 1"
                    print(f"[VALIDATION] Query: {query}")

                    # Prepare candidate values for phone numbers
                    if identifier_type.lower() in ['phone', 'phone_number', 'mobile']:
                        candidates, normalized_input = normalize_phone_variants(identifier_value)
                        if not candidates:
                            candidates = [identifier_value]
                    else:
                        candidates = [identifier_value]
                        normalized_input = None

                    for candidate in candidates:
                        print(f"[VALIDATION] Trying value: {candidate}")
                        try:
                            result = self.db.execute_query(query, (candidate,))

                            if result:
                                # Extract user_id from the result
                                user_id = result[0].get('id') or result[0].get('user_id') or result[0].get('customer_id')

                                stored_value = result[0].get(col)
                                _, normalized_stored = normalize_phone_variants(stored_value) if stored_value else ([], None)

                                self.validated_user = {
                                    'user_id': user_id,
                                    'table': table,
                                    'data': result[0]
                                }

                                if normalized_stored:
                                    self.validated_user['normalized_phone'] = normalized_stored
                                elif normalized_input:
                                    self.validated_user['normalized_phone'] = normalized_input

                                print(f"\n[VALIDATION] ✅ User validated successfully!")
                                print(f"[VALIDATION] User ID: {user_id}")
                                print(f"[VALIDATION] Table: {table}")
                                print(f"[VALIDATION] User Data: {json.dumps({k: serialize_result(v) for k, v in result[0].items()}, indent=2)}")
                                if self.validated_user.get('normalized_phone'):
                                    print(f"[VALIDATION] Normalized Phone: {self.validated_user['normalized_phone']}")
                                print("="*80 + "\n")
                                return self.validated_user
                        except Exception as e:
                            print(f"[VALIDATION] Error querying {table} with value {candidate}: {str(e)}")
                            continue
        
        print(f"[VALIDATION] ❌ User not found")
        print("="*80 + "\n")
        return None
    
    def is_validated(self) -> bool:
        return self.validated_user is not None


# ============================================================================
# 5. SQL QUERY VALIDATOR
# ============================================================================

class SQLValidator:
    def __init__(self, schema: SchemaDiscovery):
        self.schema = schema
        # Only block truly dangerous operations
        self.blocked_keywords = ['DROP', 'TRUNCATE', 'ALTER', 'GRANT', 'REVOKE', 'CREATE DATABASE', 'DROP DATABASE']
        
    def validate_query(self, sql: str, user_id: Any) -> tuple[bool, str]:
        """Validate SQL query for safety"""
        print("\n" + "="*80)
        print("SQL VALIDATION")
        print("="*80)
        print(f"SQL: {sql}")
        print(f"User ID: {user_id}")
        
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
        
        # For UPDATE and DELETE, verify user_id filter exists
        if is_update or is_delete:
            if not self._has_user_filter(sql, user_id):
                error = "❌ UPDATE/DELETE must include user_id filter for security"
                print(f"[VALIDATION] {error}")
                print("="*80 + "\n")
                return False, error
        
        print(f"[VALIDATION] ✅ Query validated successfully")
        print("="*80 + "\n")
        return True, "✅ Query validated"
    
    def _extract_tables(self, parsed) -> List[str]:
        """Extract table names from parsed SQL"""
        tables = []
        from_seen = False
        update_seen = False
        
        for token in parsed.tokens:
            # Handle UPDATE statements
            if token.ttype is Keyword and token.value.upper() == 'UPDATE':
                update_seen = True
                continue
            
            if update_seen and isinstance(token, Identifier):
                tables.append(token.get_real_name())
                update_seen = False
            
            # Handle SELECT statements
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
    
    def _has_user_filter(self, sql: str, user_id: Any) -> bool:
        """Check if SQL includes user_id filter"""
        # Pattern to match user_id = <value> or user_id=<value>
        pattern = rf"user_id\s*=\s*{user_id}"
        has_filter = re.search(pattern, sql, re.IGNORECASE) is not None
        print(f"[VALIDATION] User filter check: {has_filter}")
        return has_filter


# ============================================================================
# 6. LLM QUERY GENERATOR
# ============================================================================

class QueryGenerator:
    def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
        self.client = OpenAI(api_key=config.openai_api_key)
        self.schema = schema
    
#     def generate_sql(self, natural_query: str, user_id: Any) -> tuple[str, bool]:
#         """Generate SQL from natural language using LLM. Returns (sql, is_write)"""
#         print("\n" + "="*80)
#         print("LLM SQL GENERATION")
#         print("="*80)
#         print(f"Natural Language Query: {natural_query}")
#         print(f"User ID: {user_id}")
        
#         # Build schema context
#         schema_context = self._build_schema_context()
        
#         # Detect if this is a write operation
#         is_write = self._is_write_operation(natural_query)
#         print(f"[LLM] Detected operation type: {'WRITE' if is_write else 'READ'}")
        
#         prompt = f"""You are a SQL query generator for MySQL. Convert natural language to SQL.

# DATABASE SCHEMA:
# {schema_context}

# CRITICAL RULES:
# 1. The validated user_id is: {user_id}
# 2. For SELECT queries: Always include WHERE user_id = {user_id} to filter by authenticated user
# 3. For UPDATE queries: Always include WHERE user_id = {user_id} to only modify authenticated user's data
# 4. For INSERT queries: Always include user_id = {user_id} in the VALUES
# 5. For DELETE queries: Always include WHERE user_id = {user_id} to only delete authenticated user's data
# 6. Only use tables and columns from the schema above
# 7. Use proper SQL syntax for MySQL
# 8. Return ONLY the SQL query, no explanation, no markdown, no code blocks
# 9. For update operations, use UPDATE statement with SET clause
# 10. For queries about verifying identity or contact details, select key user fields (name, email, phone)

# OPERATION TYPE DETECTION:
# - If query contains "update", "change", "set", "modify", "edit" → Generate UPDATE statement
# - If query contains "add", "create", "insert" → Generate INSERT statement
# - If query contains "delete", "remove" → Generate DELETE statement
# - Otherwise → Generate SELECT statement

# EXAMPLES:

# Query: "what is my email"
# SQL: SELECT email FROM users WHERE user_id = {user_id}

# Query: "update my email to newemail@example.com"
# SQL: UPDATE users SET email = 'newemail@example.com' WHERE user_id = {user_id}

# Query: "change phone number to 9876543210"
# SQL: UPDATE users SET phone = '9876543210' WHERE user_id = {user_id}

# Query: "set my status to active"
# SQL: UPDATE users SET status = 'active' WHERE user_id = {user_id}

# Query: "update mailing address to Kamum, Hyderabad"
# SQL: UPDATE users SET address = 'Kamum, Hyderabad' WHERE user_id = {user_id}

# USER QUERY: {natural_query}

# SQL:"""
        
#         print(f"\n[LLM] Sending prompt to OpenAI...")
#         print(f"[LLM] Prompt length: {len(prompt)} characters")
        
#         response = self.client.chat.completions.create(
#             model="gpt-4o-mini",
#             messages=[{"role": "user", "content": prompt}],
#             temperature=0
#         )
        
#         sql = response.choices[0].message.content.strip()
#         sql = sql.replace('```sql', '').replace('```', '').strip()
        
#         print(f"\n[LLM] ✅ SQL Generated:")
#         print(f"[LLM] {sql}")
#         print(f"[LLM] Operation type: {'WRITE' if is_write else 'READ'}")
#         print("="*80 + "\n")
        
#         return sql, is_write





    def generate_sql(self, natural_query: str, user_id: Any) -> tuple[str, bool]:
        """Generate SQL from natural language using LLM. Returns (sql, is_write)"""
        print("\n" + "="*80)
        print("LLM SQL GENERATION")
        print("="*80)
        print(f"Natural Language Query: {natural_query}")
        print(f"User ID: {user_id}")
        
        # Build schema context
        schema_context = self._build_schema_context()
        
        # Detect if this is a write operation
        is_write = self._is_write_operation(natural_query)
        print(f"[LLM] Detected operation type: {'WRITE' if is_write else 'READ'}")
        
        prompt = f"""You are a SQL query generator for MySQL. Convert natural language to SQL.

    DATABASE SCHEMA:
    {schema_context}

    CRITICAL RULES:
    1. The validated user_id is: {user_id}
    2. Generate ONLY ONE SQL statement - no semicolons, no multiple queries
    3. For SELECT queries: Always include WHERE user_id = {user_id}
    4. For UPDATE queries: Always include WHERE user_id = {user_id}
    5. For INSERT queries: Always include user_id = {user_id} in VALUES
    6. For DELETE queries: Always include WHERE user_id = {user_id}
    7. Only use tables and columns from the schema above
    8. Use proper SQL syntax for MySQL
    9. Return ONLY the SQL query, no explanation, no markdown, no code blocks
    10. DO NOT chain multiple SQL statements
    11. DO NOT use semicolons
    12. Generate ONE query that accomplishes the task

    OPERATION TYPE DETECTION:
    - If query contains "update", "change", "set", "modify", "edit" → Generate UPDATE statement
    - If query contains "add", "create", "insert" → Generate INSERT statement
    - If query contains "delete", "remove" → Generate DELETE statement
    - If query contains "retrieve", "get", "show", "what is", "find" → Generate SELECT statement
    - Otherwise → Generate SELECT statement

    EXAMPLES:

    Query: "what is my email"
    SQL: SELECT email FROM users WHERE user_id = {user_id}

    Query: "retrieve my address"
    SQL: SELECT address FROM users WHERE user_id = {user_id}

    Query: "show shipping address"
    SQL: SELECT shipping_address FROM users WHERE user_id = {user_id}

    Query: "update my email to newemail@example.com"
    SQL: UPDATE users SET email = 'newemail@example.com' WHERE user_id = {user_id}

    Query: "change phone number to 9876543210"
    SQL: UPDATE users SET phone = '9876543210' WHERE user_id = {user_id}

    Query: "update order date to 2024-11-25 for laptop"
    SQL: UPDATE orders SET order_date = '2024-11-25' WHERE user_id = {user_id} AND product_name LIKE '%laptop%'

    USER QUERY: {natural_query}

    SQL:"""
        
        print(f"\n[LLM] Sending prompt to OpenAI...")
        print(f"[LLM] Prompt length: {len(prompt)} characters")
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        sql = response.choices[0].message.content.strip()
        sql = sql.replace('```sql', '').replace('```', '').strip()
        
        # VALIDATION: Remove any trailing semicolons
        sql = sql.rstrip(';').strip()
        
        # VALIDATION: Check for multiple statements
        if ';' in sql:
            print(f"[LLM] ⚠️  Multiple statements detected, taking only first statement")
            sql = sql.split(';')[0].strip()
        
        print(f"\n[LLM] ✅ SQL Generated:")
        print(f"[LLM] {sql}")
        print(f"[LLM] Operation type: {'WRITE' if is_write else 'READ'}")
        print("="*80 + "\n")
        
        return sql, is_write
    
    # def _is_write_operation(self, query: str) -> bool:
    #     """Detect if query is a write operation"""
    #     query_lower = query.lower()
    #     write_keywords = [
    #         'update', 'change', 'set', 'modify', 'edit',
    #         'insert', 'add', 'create',
    #         'delete', 'remove'
    #     ]
    #     return any(keyword in query_lower for keyword in write_keywords)
    


    def _is_write_operation(self, query: str) -> bool:
        """Detect if query is a write operation"""
        query_lower = query.lower().strip()
        
        # Explicit READ keywords - prioritize these
        read_keywords = [
            'retrieve', 'get', 'show', 'display', 'find', 'fetch',
            'what is', 'what are', 'tell me', 'give me', 'list'
        ]
        
        # Check for read keywords first
        if any(keyword in query_lower for keyword in read_keywords):
            print(f"[LLM] Detected READ operation (found: {[k for k in read_keywords if k in query_lower]})")
            return False
        
        # Write keywords
        write_keywords = [
            'update', 'change', 'set', 'modify', 'edit',
            'insert', 'add', 'create',
            'delete', 'remove'
        ]
        
        is_write = any(keyword in query_lower for keyword in write_keywords)
        
        if is_write:
            print(f"[LLM] Detected WRITE operation (found: {[k for k in write_keywords if k in query_lower]})")
        
        return is_write
    def _build_schema_context(self) -> str:
        """Build schema description for LLM"""
        context = []
        for table, info in self.schema.schema_cache.items():
            cols = ', '.join(info['columns'])
            context.append(f"Table: {table}\nColumns: {cols}")
            
            # Add column details
            col_details = []
            for col_info in info['column_details']:
                col_name = col_info['COLUMN_NAME']
                col_type = col_info['DATA_TYPE']
                col_details.append(f"  - {col_name} ({col_type})")
            if col_details:
                context.append('\n'.join(col_details))
            
            # Add foreign keys
            if 'foreign_keys' in info:
                for fk in info['foreign_keys']:
                    context.append(f"  FK: {fk['column']} -> {fk['references']}")
        
        return '\n\n'.join(context)


# ============================================================================
# 7. RESPONSE FORMATTER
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
        print(f"[NLP] Sample data: {serialized[0] if serialized else 'N/A'}")
        
        prompt = f"""You are a data formatter. Your ONLY job is to convert database query results into a natural language answer with the actual data values. You are NOT an agent, assistant, or chatbot. Do NOT add greetings, questions, or follow-up statements.

USER'S QUESTION: {query}

DATABASE RESULTS:
{json.dumps(serialized, indent=2)}

STRICT RULES - FOLLOW EXACTLY:
1. **ONLY return the requested data** - Include the actual values from the database results.
2. **NO greetings** - Do NOT say "Hi", "Hello", "Thank you", etc.
3. **NO follow-up questions** - Do NOT ask "How can I assist you?", "Can I help you?", etc.
4. **NO acknowledgments** - Do NOT say "I have your...", "I found...", "Retrieving...", etc.
5. **Just the facts** - State the data directly in natural language.
6. **Be concise** - 1-2 sentences maximum, stating only the requested information.

EXAMPLES:

Question: "get customer email address"
Data: [{{"email": "xxxx@example.com", "name": "xxx"}}]
CORRECT: "Your email address is xxxx@example.com."
WRONG: "Hi Sai, how can I help you today?" (contains greeting and question)

Question: "what is my phone number"
Data: [{{"phone": "xxxxxxxx", "name": "Sai"}}]
CORRECT: "Your phone number is xxxxxxxxx."
WRONG: "I found your record." (no data included)

Question: "account details"
Data: [{{"name": "Sai", "email": "sai@example.com", "phone": "9876543210"}}]
CORRECT: "Name: Sai, Email: sai@example.com, Phone: 9876543210."

CRITICAL: You are a TOOL, not an AGENT. Return ONLY the data in natural language. No conversation, no questions, no greetings, no acknowledgments.

Answer:"""
        
        print(f"\n[NLP] Sending to OpenAI for formatting...")
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        nlp_answer = response.choices[0].message.content.strip()
        
        print(f"\n[NLP] ✅ Formatted response:")
        print(f"[NLP] {nlp_answer}")
        print("="*80 + "\n")
        
        return nlp_answer


# ============================================================================
# 8. SESSION MANAGER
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
# 9. MAIN SQL SERVER
# ============================================================================

class SQLMCPServer:
    def __init__(self):
        self.config = DatabaseConfig()
        self.db = DatabaseConnection(self.config)
        self.schema = None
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
        
        self.validator = UserValidator(self.db, self.schema)
        self.query_gen = QueryGenerator(self.config, self.schema)
        self.sql_validator = SQLValidator(self.schema)
        self.response_formatter = ResponseFormatter(self.config)
        
        print("\n✅ SQL Server initialized and ready!")
        print("="*80 + "\n")
    
    # def handle_query(self, user_query: str) -> Dict:
    #     """Handle both read and write queries"""
    #     print("\n" + "="*80)
    #     print("HANDLING USER QUERY")
    #     print("="*80)
    #     print(f"Query: {user_query}")
        
    #     if not self.validator.is_validated():
    #         error = 'Session expired or user not validated'
    #         print(f"[QUERY] ❌ {error}")
    #         print("="*80 + "\n")
    #         return {'status': 'error', 'message': error}

    #     user_id = self.validator.validated_user['user_id']
    #     print(f"[QUERY] User ID: {user_id}")
        
    #     try:
    #         # Generate SQL
    #         sql, is_write = self.query_gen.generate_sql(user_query, user_id)
            
    #         print(f"\n[QUERY] Generated SQL: {sql}")
    #         print(f"[QUERY] Operation Type: {'WRITE' if is_write else 'READ'}")
            
    #         # Validate SQL
    #         is_valid, msg = self.sql_validator.validate_query(sql, user_id)
            
    #         if not is_valid:
    #             print(f"[QUERY] ❌ Query validation failed: {msg}")
    #             print("="*80 + "\n")
    #             return {'status': 'error', 'message': f'Invalid query: {msg}'}
            
    #         print(f"[QUERY] ✅ SQL Query Validated")
            
    #         # Execute query
    #         results = self.db.execute_query(sql, is_write=is_write)
            
    #         if is_write:
    #             # For write operations
    #             print(f"[QUERY] Write operation completed")
    #             nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
    #         else:
    #             # For read operations
    #             print(f"[QUERY] Read operation completed: {len(results)} record(s) found")
    #             nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
    #         print(f"\n[QUERY] ✅ Final Response: {nlp_answer}")
    #         print("="*80 + "\n")
            
    #     #     return {
    #     #         'status': 'success',
    #     #         'answer': nlp_answer,
    #     #         'sql': sql,
    #     #         'count': len(results) if isinstance(results, list) else results.get('rows_affected', 0)
    #     #     }
            
    #     # except Exception as e:
    #     #     error = str(e)
    #     #     print(f"[QUERY] ❌ Error processing query: {error}")
    #     #     print("="*80 + "\n")
    #     #     return {'status': 'error', 'message': error}

    #         return {
    #         'status': 'success',
    #         'answer': nlp_answer,
    #         'sql': sql,
    #         'count': len(results) if isinstance(results, list) else results.get('rows_affected', 0)
    #     }
        
    #     except Exception as e:
    #         error = str(e)
    #         print(f"[QUERY] ❌ Error processing query: {error}")
    #         print("="*80 + "\n")
    #         return {'status': 'error', 'message': error}
    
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

        user_id = self.validator.validated_user['user_id']
        print(f"[QUERY] User ID: {user_id}")
        
        try:
            # Generate SQL
            sql, is_write = self.query_gen.generate_sql(user_query, user_id)
            
            print(f"\n[QUERY] Generated SQL: {sql}")
            print(f"[QUERY] Operation Type: {'WRITE' if is_write else 'READ'}")
            
            # Validate SQL
            is_valid, msg = self.sql_validator.validate_query(sql, user_id)
            
            if not is_valid:
                print(f"[QUERY] ❌ Query validation failed: {msg}")
                print("="*80 + "\n")
                return {'status': 'error', 'message': f'Invalid query: {msg}'}
            
            print(f"[QUERY] ✅ SQL Query Validated")
            
            # Execute query
            results = self.db.execute_query(sql, is_write=is_write)
            
            if is_write:
                # For write operations
                print(f"[QUERY] Write operation completed")
                nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            else:
                # For read operations
                print(f"[QUERY] Read operation completed: {len(results) if isinstance(results, list) else 0} record(s) found")
                nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
            print(f"\n[QUERY] ✅ Final Response: {nlp_answer}")
            print("="*80 + "\n")
            
            # Safe count calculation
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
# 10. FASTAPI SERVER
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
    query: Optional[str] = ""  # ← Make it optional with empty default
    phone: Optional[str] = None
    session_id: str

# @app.post("/query")
# async def query_endpoint(data: QueryRequest):
#     print("\n" + "="*80)
#     print("API REQUEST RECEIVED")
#     print("="*80)
#     print(f"Session ID: {data.session_id}")
#     print(f"Phone: {data.phone if data.phone else 'Not provided'}")
#     print(f"Query: {data.query}")
#     print("="*80)
    
#     conv_id = data.session_id
#     session = server.session_manager.get_session(conv_id)

#     # If no session exists, validate user first
#     if not session:
#         print("\n[API] No existing session found")
        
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
        
#         # If no query provided, just return validation success
#         if not data.query or not data.query.strip():
#             response = {"answer": "Account verified successfully. How can I help you?"}
#             print(f"[API] Response: {response}")
#             return response
        
#         print(f"[API] User validated and session created")
#     else:
#         # Restore validated user from existing session
#         print(f"[API] Restoring session")
#         server.validator.validated_user = session
    
#     # If query is empty or just whitespace, return error
#     if not data.query or not data.query.strip():
#         response = {"answer": "How can I help you today?"}
#         print(f"[API] Response: {response}")
#         return response
    
#     # Process the query
#     print(f"\n[API] Processing query...")
#     response = server.handle_query(data.query.strip())
    
#     final_response = {"answer": response.get('answer', response.get('message', 'Error'))}
#     print(f"\n[API] Final Response: {final_response}")
#     print("="*80 + "\n")
    
#     return final_response





@app.post("/query")
async def query_endpoint(data: QueryRequest):
    """
    Main query endpoint - handles both validation and queries
    """
    print("\n" + "="*80)
    print("API REQUEST RECEIVED")
    print("="*80)
    print(f"Session ID: {data.session_id}")
    print(f"Phone: {data.phone if data.phone else 'Not provided'}")
    print(f"Query: {data.query if data.query else 'Not provided'}")
    print("="*80)
    
    conv_id = data.session_id
    
    # CRITICAL: Don't use cached session for validation
    session = server.session_manager.get_session(conv_id)

    # If no session exists, validate user first
    if not session:
        print("\n[API] No existing session found - validation required")
        
        if not data.phone:
            response = {"answer": "Please provide your phone number to continue."}
            print(f"[API] Response: {response}")
            return response
        
        print(f"[API] Validating user with phone: {data.phone}")
        
        # Validate using phone number
        user = server.validator.validate_user('phone', data.phone)
        if not user:
            response = {"answer": "Invalid phone number. Please try again."}
            print(f"[API] Response: {response}")
            return response
        
        # Create session with validated user
        server.session_manager.create_session(conv_id, user)
        server.validator.validated_user = user
        
        print(f"[API] User validated and session created")
        
        # If no query provided, just return validation success
        if not data.query or not data.query.strip():
            response = {"answer": "Account verified successfully. How can I help you?"}
            print(f"[API] Response: {response}")
            return response
    else:
        # Restore validated user from existing session
        print(f"[API] Restoring existing session")
        server.validator.validated_user = session
    
    # CRITICAL: Check if query exists before processing
    if not data.query or not data.query.strip():
        response = {"answer": "How can I help you today?"}
        print(f"[API] Response: {response}")
        return response
    
    # Process the query - THIS MUST EXECUTE
    print(f"\n[API] ===== PROCESSING QUERY START =====")
    
    try:
        query_response = server.handle_query(data.query.strip())
        
        print(f"[API] ===== PROCESSING QUERY END =====")
        print(f"[API] Query response status: {query_response.get('status')}")
        print(f"[API] Query response answer: {query_response.get('answer')}")
        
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

# if __name__ == "__main__":
#     print("\n" + "="*80)
#     print("STARTING UVICORN SERVER")
#     print("="*80)
#     print("Host: 0.0.0.0")
#     print("Port: 8003")
#     print("="*80 + "\n")
    
#     uvicorn.run(app, host="0.0.0.0", port=8003)