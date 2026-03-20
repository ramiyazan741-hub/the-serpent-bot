import json
import os
import random
import string
import logging
from datetime import datetime

# Setup logging for database
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_file='db.json'):
        self.db_file = db_file
        try:
            if not os.path.exists(self.db_file):
                self.data = {
                    "users": {}, # {user_id: {name, role, balance, team: [], parent_id, joined_at, invite_code, username}}
                    "services": {}, # {service_id: {name, price, commission_rates}}
                    "orders": [], # [{order_id, user_id, service_id, status, customer_data, activation_code, timestamp}]
                    "tasks": [], # [{task_id, title, description, reward, status, completed_by: []}]
                    "settings": {
                        "payment_methods": [],
                        "levels": ["موظف", "قائد", "إمبراطور"]
                    }
                }
                self.save()
            else:
                with open(self.db_file, 'r', encoding='utf-8') as f:
                    self.data = json.load(f)
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
            self.data = {"users": {}, "services": {}, "orders": [], "tasks": [], "settings": {"payment_methods": [], "levels": ["موظف", "قائد", "إمبراطور"]}}

    def save(self):
        try:
            with open(self.db_file, 'w', encoding='utf-8') as f:
                json.dump(self.data, f, ensure_ascii=False, indent=4)
        except Exception as e:
            logger.error(f"Error saving database: {e}")

    # User Management
    def add_user(self, user_id, name, role="موظف", parent_id=None, username=None):
        try:
            user_id = str(user_id)
            if user_id in self.data["users"]:
                if username: self.data["users"][user_id]["username"] = username
                self.save()
                return False
            self.data["users"][user_id] = {
                "name": name,
                "role": role,
                "username": username,
                "balance": 0.0,
                "team": [],
                "parent_id": str(parent_id) if parent_id else None,
                "joined_at": datetime.now().isoformat(),
                "invite_code": ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            }
            if parent_id:
                parent_id = str(parent_id)
                if parent_id in self.data["users"]:
                    if user_id not in self.data["users"][parent_id].get("team", []):
                        if "team" not in self.data["users"][parent_id]: self.data["users"][parent_id]["team"] = []
                        self.data["users"][parent_id]["team"].append(user_id)
            self.save()
            return True
        except Exception as e:
            logger.error(f"Error adding user: {e}")
            return False

    def delete_user(self, user_id):
        try:
            user_id = str(user_id)
            if user_id in self.data["users"]:
                del self.data["users"][user_id]
                self.save()
                return True
            return False
        except: return False

    def get_user_by_invite_code(self, code):
        try:
            for uid, udata in self.data["users"].items():
                if udata.get("invite_code") == code:
                    return uid
            return None
        except: return None

    def get_user(self, user_id):
        return self.data["users"].get(str(user_id))

    # Service Management
    def add_service(self, name, price, commission_rates):
        try:
            service_id = str(len(self.data["services"]) + 1)
            self.data["services"][service_id] = {
                "name": name,
                "price": float(price),
                "commission_rates": commission_rates # {role: amount}
            }
            self.save()
            return service_id
        except Exception as e:
            logger.error(f"Error adding service: {e}")
            return None

    def delete_service(self, service_id):
        try:
            service_id = str(service_id)
            if service_id in self.data["services"]:
                del self.data["services"][service_id]
                self.save()
                return True
            return False
        except: return False

    def add_balance(self, user_id, amount):
        try:
            user_id = str(user_id)
            if user_id in self.data["users"]:
                self.data["users"][user_id]["balance"] = float(self.data["users"][user_id].get("balance", 0)) + float(amount)
                self.save()
                return True
            return False
        except Exception as e:
            logger.error(f"Error adding balance: {e}")
            return False

    # Order Management
    def create_order(self, user_id, service_id, customer_data):
        try:
            order_id = str(len(self.data["orders"]) + 1)
            order = {
                "order_id": order_id,
                "user_id": str(user_id),
                "service_id": str(service_id),
                "status": "pending",
                "customer_data": customer_data,
                "activation_code": None,
                "timestamp": datetime.now().isoformat()
            }
            self.data["orders"].append(order)
            self.save()
            return order_id
        except Exception as e:
            logger.error(f"Error creating order: {e}")
            return None

    def update_order(self, order_id, status, activation_code=None):
        try:
            for order in self.data["orders"]:
                if order["order_id"] == str(order_id):
                    order["status"] = status
                    if activation_code:
                        order["activation_code"] = activation_code
                    self.save()
                    return True
            return False
        except Exception as e:
            logger.error(f"Error updating order: {e}")
            return False

    def get_leaderboard(self):
        try:
            users = []
            for uid, udata in self.data["users"].items():
                users.append({"name": udata["name"], "balance": udata.get("balance", 0), "role": udata["role"]})
            return sorted(users, key=lambda x: x["balance"], reverse=True)[:10]
        except: return []

    def add_task(self, title, description, reward):
        try:
            task_id = str(len(self.data["tasks"]) + 1)
            self.data["tasks"].append({
                "task_id": task_id,
                "title": title,
                "description": description,
                "reward": float(reward),
                "status": "active",
                "completed_by": []
            })
            self.save()
            return task_id
        except: return None

    def complete_task(self, task_id, user_id):
        try:
            for task in self.data["tasks"]:
                if task["task_id"] == str(task_id):
                    if str(user_id) not in task.get("completed_by", []):
                        if "completed_by" not in task: task["completed_by"] = []
                        task["completed_by"].append(str(user_id))
                        self.add_balance(user_id, task["reward"])
                        self.save()
                        return True
            return False
        except: return False

    def add_payment_method(self, name, details):
        try:
            if "payment_methods" not in self.data["settings"]:
                self.data["settings"]["payment_methods"] = []
            self.data["settings"]["payment_methods"].append({"name": name, "details": details})
            self.save()
        except: pass

    def get_stats(self):
        try:
            total_sales = sum(s['price'] for o in self.data['orders'] if o['status'] == 'approved' for s_id, s in self.data['services'].items() if s_id == o['service_id'])
            total_commissions = sum(float(u.get('balance', 0)) for u in self.data['users'].values())
            
            today_str = datetime.now().strftime('%Y-%m-%d')
            today_orders = [o for o in self.data['orders'] if o.get('timestamp', '').startswith(today_str)]
            today_sales = sum(s['price'] for o in today_orders if o['status'] == 'approved' for s_id, s in self.data['services'].items() if s_id == o['service_id'])
            today_users = len([u for u in self.data['users'].values() if u.get('joined_at', '').startswith(today_str)])
            
            pending_orders_count = len([o for o in self.data["orders"] if o["status"] == "pending"])
            
            return {
                "total_users": len(self.data["users"]),
                "total_orders": len(self.data["orders"]),
                "approved_orders": len([o for o in self.data["orders"] if o["status"] == "approved"]),
                "total_sales": total_sales,
                "total_commissions": total_commissions,
                "today_sales": today_sales,
                "today_users": today_users,
                "pending_orders_count": pending_orders_count
            }
        except: return {"total_users": 0, "total_orders": 0, "approved_orders": 0, "total_sales": 0, "total_commissions": 0, "today_sales": 0, "today_users": 0, "pending_orders_count": 0}

    def check_auto_promotion(self, user_id):
        try:
            user_id = str(user_id)
            user = self.data["users"].get(user_id)
            if not user or user["role"] != "موظف":
                return False
            
            if len(user.get("team", [])) >= 5 or float(user.get("balance", 0)) >= 1000:
                user["role"] = "قائد"
                self.save()
                return True
            return False
        except: return False

    def get_backup_data(self):
        try:
            return json.dumps(self.data, ensure_ascii=False, indent=4)
        except: return "{}"

db = Database()
