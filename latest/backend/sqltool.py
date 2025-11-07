

import os
from dotenv import load_dotenv
import pymysql
from pymysql import cursors
from typing import Dict, List, Optional, Any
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
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return obj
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
            raise ValueError(f"Missing: {', '.join(missing)}")


# ============================================================================
# 2. DATABASE CONNECTION
# ============================================================================

class DatabaseConnection:
    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.connection = None
        
    def connect(self):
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
                autocommit=True
            )
            print(f"✅ Connected to MySQL")
            return True
        except Exception as e:
            print(f"❌ Connection failed: {e}")
            return False
    
    def ensure_connection(self):
        try:
            if not self.connection or not self.connection.open:
                return self.connect()
            self.connection.ping(reconnect=True)
            return True
        except:
            return self.connect()
    
    def execute_query(self, query: str, params: tuple = None):
        self.ensure_connection()
        with self.connection.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
# ============================================================================
# 3. SCHEMA DISCOVERY
# ============================================================================

class SchemaDiscovery:
    def __init__(self, db_connection: DatabaseConnection):
        self.db = db_connection
        self.schema_cache = {}
        
    def discover_all_tables(self) -> List[str]:
        """Get all table names"""
        query = """
            SELECT TABLE_NAME 
            FROM INFORMATION_SCHEMA.TABLES 
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_TYPE = 'BASE TABLE'
        """
        tables = self.db.execute_query(query)
        table_names = [t['TABLE_NAME'] for t in tables]
        print(f"📊 Discovered {len(table_names)} tables: {table_names}")
        return table_names
    
    def discover_columns(self, table_name: str) -> List[Dict]:
        """Get all columns for a table"""
        query = """
            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_KEY
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """
        columns = self.db.execute_query(query, (table_name,))
        return columns
    
    def discover_foreign_keys(self) -> List[Dict]:
        """Get foreign key relationships"""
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
        return self.db.execute_query(query)
    
    def build_full_schema(self) -> Dict:
        """Build complete schema metadata"""
        print("🔍 Discovering schema...")
        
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
        print(f"✅ Schema discovery complete!")
        return schema
    
    def find_user_tables(self) -> Dict[str, str]:
        """Find tables with user-related columns"""
        user_columns = ['user_id', 'userid', 'customer_id', 'customerid', 'user_name', 'username']
        user_tables = {}
        
        for table, info in self.schema_cache.items():
            for col in info['columns']:
                if col.lower() in user_columns:
                    user_tables[table] = col
                    break
        
        print(f"👤 User-related tables: {user_tables}")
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
        print(f"🔐 Validating user: {identifier_type}={identifier_value}")
        
        # Find user table (common names)
        user_tables = ['users', 'customers', 'accounts', 'user']
        
        for table in user_tables:
            if table in self.schema.schema_cache:
                columns = self.schema.schema_cache[table]['columns']
                
                # Build WHERE clause based on identifier type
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
                    query = f"SELECT * FROM {table} WHERE {col} = %s LIMIT 1"
                    result = self.db.execute_query(query, (identifier_value,))
                    
                    if result:
                        # Extract user_id from the result
                        user_id = result[0].get('id') or result[0].get('user_id') or result[0].get('customer_id')
                        
                        self.validated_user = {
                            'user_id': user_id,
                            'table': table,
                            'data': result[0]
                        }
                        print(f"✅ User validated: {self.validated_user}")
                        return self.validated_user
        
        print(f"❌ User not found")
        return None
    def is_validated(self) -> bool:
            return self.validated_user is not None


# ============================================================================
# 5. SQL QUERY VALIDATOR
# ============================================================================

class SQLValidator:
    def __init__(self, schema: SchemaDiscovery):
        self.schema = schema
        self.blocked_keywords = ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'TRUNCATE', 'GRANT', 'REVOKE']
    
    def validate_query(self, sql: str, user_id: Any) -> tuple[bool, str]:
        """Validate SQL query for safety"""
        sql_upper = sql.upper()
        
        # Check for blocked keywords
        for keyword in self.blocked_keywords:
            if keyword in sql_upper:
                return False, f"❌ Blocked keyword: {keyword}"
        
        # Must be SELECT
        if not sql_upper.strip().startswith('SELECT'):
            return False, "❌ Only SELECT queries allowed"
        
        # Parse SQL
        parsed = sqlparse.parse(sql)[0]
        
        # Extract table names
        tables = self._extract_tables(parsed)
        
        # Validate tables exist
        for table in tables:
            if table not in self.schema.schema_cache:
                return False, f"❌ Unknown table: {table}"
        
        # Extract columns (basic check)
        # Note: Full column validation would require more complex parsing
        
        # Check if user filter exists
        if not self._has_user_filter(sql, user_id):
            return False, "❌ Missing user filter (user_id restriction required)"
        
        return True, "✅ Query validated"
    
    def _extract_tables(self, parsed) -> List[str]:
        """Extract table names from parsed SQL"""
        tables = []
        from_seen = False
        
        for token in parsed.tokens:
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
        pattern = f"user_id\\s*=\\s*{user_id}"
        return re.search(pattern, sql, re.IGNORECASE) is not None

# ============================================================================
# 6. LLM QUERY GENERATOR
# ============================================================================

class QueryGenerator:
    def __init__(self, config: DatabaseConfig, schema: SchemaDiscovery):
        self.client = OpenAI(api_key=config.openai_api_key)
        self.schema = schema
    
    def generate_sql(self, natural_query: str, user_id: Any) -> str:
        """Generate SQL from natural language using LLM"""
        print(f"🤖 Generating SQL for: {natural_query}")
        
        # Build schema context
        schema_context = self._build_schema_context()
        
        prompt = f"""You are a SQL query generator. Convert natural language to SQL.

DATABASE SCHEMA:
{schema_context}

RULES:
1. Only generate SELECT queries
2. ALWAYS include WHERE user_id = {user_id}
3. Never use input user_id — use {user_id} only
4. Only use tables and columns from the schema above
5. Use proper SQL syntax for MySQL
6. Return ONLY the SQL query, no explanation
7. For queries about verifying identity, contact details, or account information, select the key user fields (e.g., name, email, phone) instead of returning a single column.


USER QUERY: {natural_query}

SQL:"""
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        sql = response.choices[0].message.content.strip()
        sql = sql.replace('```sql', '').replace('```', '').strip()
        
        print(f"📝 Generated SQL: {sql}")
        return sql
    
    def _build_schema_context(self) -> str:
        """Build schema description for LLM"""
        context = []
        for table, info in self.schema.schema_cache.items():
            cols = ', '.join(info['columns'])
            context.append(f"Table: {table}\nColumns: {cols}")
            if 'foreign_keys' in info:
                for fk in info['foreign_keys']:
                    context.append(f"  FK: {fk['column']} -> {fk['references']}")
        return '\n\n'.join(context)

class ResponseFormatter:
    def __init__(self, config: DatabaseConfig):
        self.client = OpenAI(api_key=config.openai_api_key)
    
    def format_to_nlp(self, query: str, results: List[Dict]) -> str:
        if not results:
            return "No records found."
        
        serialized = []
        for row in results:
            serialized.append({k: serialize_result(v) for k, v in row.items()})
        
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
WRONG: "Thank you, Mr. xxx. How can I assist you today?" (contains greeting and question)
WRONG: "I have your email address ready, Mr. xxx." (acknowledgment without data)

Question: "what is my phone number"
Data: [{{"phone": "xxxxxxxx", "name": "Sai"}}]
CORRECT: "Your phone number is xxxxxxxxx."
WRONG: "I found your record." (no data included)
WRONG: "Your phone number is xxxxxxxxx. How can I assist you?" (contains follow-up question)

Question: "account details"
Data: [{{"name": "Sai", "email": "sai@example.com", "phone": "9876543210"}}]
CORRECT: "Name: Sai, Email: sai@example.com, Phone: 9876543210."
WRONG: "I have your account details ready, Mr. Sai. How can I assist you further today?" (contains acknowledgment and question)

Question: "show my order details"
Data: [{{"order_id": 123, "amount": 99.99, "date": "2024-01-15"}}]
CORRECT: "You have order #123 for $99.99 placed on January 15, 2024."
WRONG: "Retrieving your order details now. You have order #123..." (contains acknowledgment)

CRITICAL: You are a TOOL, not an AGENT. Return ONLY the data in natural language. No conversation, no questions, no greetings, no acknowledgments.

Answer:"""
        
        response = self.client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        
        nlp_answer = response.choices[0].message.content.strip()
        return nlp_answer
    




class SessionManager:
    def __init__(self):
        # self.session_manager = SessionManager() 
        self.sessions = {}
    
    def create_session(self, conversation_id: str, user_data: Dict):
        self.sessions[conversation_id] = user_data
    
    def get_session(self, conversation_id: str) -> Optional[Dict]:
        return self.sessions.get(conversation_id)
    
    def is_validated(self, conversation_id: str) -> bool:
        return conversation_id in self.sessions
# ============================================================================
# 7. MAIN MCP SERVER
# ============================================================================

class SQLMCPServer:
    def __init__(self):
        self.config = DatabaseConfig()
        self.db = DatabaseConnection(self.config)
        self.schema = None
        self.validator = None
        self.query_gen = None
        self.sql_validator = None
        self.response_formatter = None  # Add this
        self.session_manager = SessionManager()  
        
    def initialize(self):
        print("🚀 Initializing...")
        
        if not self.db.connect():
            raise Exception("Failed to connect")
        
        self.schema = SchemaDiscovery(self.db)
        self.schema.build_full_schema()
        
        self.validator = UserValidator(self.db, self.schema)
        self.query_gen = QueryGenerator(self.config, self.schema)
        self.sql_validator = SQLValidator(self.schema)
        self.response_formatter = ResponseFormatter(self.config)  # Add this
        
        print("✅ Ready!\n")
#     def handle_validation(self, conversation_id: str, phone: str) -> str:
#         """Handle user validation by phone"""
#         user = self.validator.validate_by_phone(phone)
        
#         if user:
#             self.session_manager.create_session(conversation_id, user)
#             return f"Thank you, I've found your account, {user['name']}! How can I help you today?"
#         else:
#             return "I couldn't find your record. Could you please confirm your phone number again?"
    
    def handle_query(self, user_query: str) -> Dict:
        if not self.validator.is_validated():
            return {'status': 'error', 'message': 'Session expired'}

        user_id = self.validator.validated_user['user_id']  # ← FROM SESSION ONLY
        # user_id = self.validator.validated_user['user_id']
        
        print(f"\n{'='*60}")
        print(f"📋 USER QUERY: {user_query}")
        print(f"{'='*60}")
        
        try:
            sql = self.query_gen.generate_sql(user_query, user_id)
            print(f"🔍 EXECUTED SQL: {sql}")
            
            is_valid, msg = self.sql_validator.validate_query(sql, user_id)
            
            if not is_valid:
                print(f"❌ Query validation failed: {msg}")
                return {'status': 'error', 'message': 'Invalid query'}
            
            print(f"✅ SQL Query Validated")
            results = self.db.execute_query(sql)
            print(f"📊 Database Results: {len(results)} record(s) found")
            if results:
                print(f"📦 Result Data: {results}")
            
            # Convert to NLP
            nlp_answer = self.response_formatter.format_to_nlp(user_query, results)
            
            print(f"💬 LLM Generated Response: {nlp_answer}")
            print(f"{'='*60}\n")
            
            return {
                'status': 'success',
                'answer': nlp_answer,
                'sql': sql,
                'count': len(results)
            }
        except Exception as e:
            print(f"❌ Error processing query: {str(e)}")
            print(f"{'='*60}\n")
            return {'status': 'error', 'message': str(e)}
        

    def validate_user(self, identifier_type: str, identifier_value: str) -> Dict:
        result = self.validator.validate_user(identifier_type, identifier_value)
        
        if result:
            return {
                'status': 'validated',
                'message': 'User verified successfully'
            }
        else:
            return {
                'status': 'failed',
                'message': 'User not found'
            }  


# # ============================================================================
# 8. EXAMPLE USAGE
# ============================================================================
# ============================================================================
# 8. FASTAPI SERVER
# ============================================================================

app = FastAPI()
server = SQLMCPServer()

@app.on_event("startup")
async def startup():
    server.initialize()

class QueryRequest(BaseModel):
    query: str
    phone: Optional[str] = None  # ← Changed from user_id to phone
    session_id: str


@app.post("/query")
async def query_endpoint(data: QueryRequest):
    conv_id = data.session_id
    session = server.session_manager.get_session(conv_id)

    # If no session exists, validate user first
    if not session:
        if not data.phone:
            return {"answer": "Please provide your phone number to continue."}
        
        # Validate using phone number
        user = server.validator.validate_user('phone', data.phone)
        if not user:
            return {"answer": "Invalid phone number. Please try again."}
        
        # Create session with validated user
        server.session_manager.create_session(conv_id, user)
        # Set validated user for query processing
        server.validator.validated_user = user
    else:
        # Restore validated user from existing session
        server.validator.validated_user = session
    
    # Process the query (validation is done, session exists)
    # If query is empty or just whitespace, return error
    if not data.query or not data.query.strip():
        return {"answer": "Please provide a query."}
    
    response = server.handle_query(data.query.strip())
    return {"answer": response.get('answer', response.get('message', 'Error'))}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8003)