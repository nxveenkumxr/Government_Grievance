from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


def build_openapi_spec(request=None):
    """Build OpenAPI 3.0.3 specification for CivicResolve REST API v1."""
    fallback = getattr(settings, "PUBLIC_BASE_URL", "https://civicconnect-portal.onrender.com")
    server_url = request.build_absolute_uri("/").rstrip("/") if request else fallback
    bearer = [{"bearerAuth": []}]

    return {
        "openapi": "3.0.3",
        "info": {
            "title": "CivicResolve Government Grievance API",
            "version": "1.0.0",
            "description": (
                "Shared REST API powering the CivicResolve Web Application and "
                "Native Android Application. Authenticate via JWT Bearer tokens."
            ),
        },
        "servers": [{"url": server_url}],
        "components": {
            "securitySchemes": {
                "bearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                }
            }
        },
        "paths": {
            "/api/v1/auth/register/": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Register a new citizen account",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": [
                                        "first_name", "last_name", "username",
                                        "email", "phone", "password", "password_confirm",
                                    ],
                                    "properties": {
                                        "first_name": {"type": "string"},
                                        "last_name": {"type": "string"},
                                        "username": {"type": "string"},
                                        "email": {"type": "string", "format": "email"},
                                        "phone": {"type": "string"},
                                        "password": {"type": "string", "format": "password"},
                                        "password_confirm": {"type": "string", "format": "password"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"201": {"description": "Citizen registered and JWT tokens issued"}},
                }
            },
            "/api/v1/auth/login/": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Login with username or email to obtain JWT tokens",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["username", "password"],
                                    "properties": {
                                        "username": {"type": "string"},
                                        "password": {"type": "string", "format": "password"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "JWT access/refresh tokens and user profile"}},
                }
            },
            "/api/v1/auth/token/refresh/": {
                "post": {
                    "tags": ["Auth"],
                    "summary": "Refresh JWT access token",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["refresh"],
                                    "properties": {"refresh": {"type": "string"}},
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "New JWT access token"}},
                }
            },
            "/api/v1/auth/profile/": {
                "get": {
                    "tags": ["Profile"],
                    "summary": "Get current user profile",
                    "security": bearer,
                    "responses": {"200": {"description": "User profile"}},
                },
                "patch": {
                    "tags": ["Profile"],
                    "summary": "Update current user profile",
                    "security": bearer,
                    "responses": {"200": {"description": "Updated user profile"}},
                },
            },
            "/api/v1/auth/change-password/": {
                "post": {
                    "tags": ["Profile"],
                    "summary": "Change current user password",
                    "security": bearer,
                    "responses": {"200": {"description": "Password updated"}},
                }
            },
            "/api/v1/departments/": {
                "get": {
                    "tags": ["Departments & Categories"],
                    "summary": "List active departments",
                    "responses": {"200": {"description": "List of departments"}},
                },
                "post": {
                    "tags": ["Departments & Categories"],
                    "summary": "Create department (Admin only)",
                    "security": bearer,
                    "responses": {"201": {"description": "Department created"}},
                },
            },
            "/api/v1/categories/": {
                "get": {
                    "tags": ["Departments & Categories"],
                    "summary": "List active complaint categories",
                    "parameters": [
                        {"name": "department", "in": "query", "schema": {"type": "integer"}}
                    ],
                    "responses": {"200": {"description": "List of categories"}},
                },
                "post": {
                    "tags": ["Departments & Categories"],
                    "summary": "Create complaint category (Admin only)",
                    "security": bearer,
                    "responses": {"201": {"description": "Category created"}},
                },
            },
            "/api/v1/officers/": {
                "get": {
                    "tags": ["Officers & Users"],
                    "summary": "List active officers and workload metrics (Admin / Dept Head)",
                    "security": bearer,
                    "responses": {"200": {"description": "Officer list with workload counts"}},
                }
            },
            "/api/v1/users/": {
                "get": {
                    "tags": ["Officers & Users"],
                    "summary": "List all users (Admin only)",
                    "security": bearer,
                    "responses": {"200": {"description": "Paginated users"}},
                }
            },
            "/api/v1/users/{id}/": {
                "patch": {
                    "tags": ["Officers & Users"],
                    "summary": "Update user role, department, or active status (Admin only)",
                    "security": bearer,
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "User updated"}},
                }
            },
            "/api/v1/complaints/": {
                "get": {
                    "tags": ["Complaints"],
                    "summary": "List role-scoped complaints with search, filters, and pagination",
                    "security": bearer,
                    "parameters": [
                        {"name": "q", "in": "query", "schema": {"type": "string"}},
                        {"name": "status", "in": "query", "schema": {"type": "string"}},
                        {"name": "priority", "in": "query", "schema": {"type": "string"}},
                        {"name": "department", "in": "query", "schema": {"type": "integer"}},
                        {"name": "category", "in": "query", "schema": {"type": "integer"}},
                    ],
                    "responses": {"200": {"description": "Paginated complaints"}},
                },
                "post": {
                    "tags": ["Complaints"],
                    "summary": "Submit a new complaint (supports multipart image/PDF upload)",
                    "security": bearer,
                    "requestBody": {
                        "required": True,
                        "content": {
                            "multipart/form-data": {
                                "schema": {
                                    "type": "object",
                                    "required": ["department", "title", "location", "description", "priority"],
                                    "properties": {
                                        "department": {"type": "integer"},
                                        "category": {"type": "integer"},
                                        "title": {"type": "string"},
                                        "location": {"type": "string"},
                                        "description": {"type": "string"},
                                        "priority": {"type": "string", "enum": ["LOW", "MEDIUM", "HIGH", "EMERGENCY"]},
                                        "image": {"type": "string", "format": "binary"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"201": {"description": "Complaint created"}},
                },
            },
            "/api/v1/complaints/{complaint_id}/": {
                "get": {
                    "tags": ["Complaints"],
                    "summary": "Get complaint details, history, and timeline",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Complaint dossier"}},
                }
            },
            "/api/v1/complaints/{complaint_id}/track/": {
                "get": {
                    "tags": ["Complaints"],
                    "summary": "Track complaint progression milestones",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Complaint tracking timeline"}},
                }
            },
            "/api/v1/complaints/{complaint_id}/assign/": {
                "post": {
                    "tags": ["Complaints"],
                    "summary": "Assign officer to complaint (Admin / Dept Head)",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Officer assigned"}},
                }
            },
            "/api/v1/complaints/{complaint_id}/status/": {
                "patch": {
                    "tags": ["Complaints"],
                    "summary": "Update complaint status, remarks, and proof document",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Status updated"}},
                }
            },
            "/api/v1/complaints/{complaint_id}/feedback/": {
                "post": {
                    "tags": ["Complaints"],
                    "summary": "Submit citizen feedback rating (1-5) after resolution",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Feedback recorded"}},
                }
            },
            "/api/v1/complaints/{complaint_id}/reopen/": {
                "post": {
                    "tags": ["Complaints"],
                    "summary": "Reopen resolved/closed/rejected complaint",
                    "security": bearer,
                    "parameters": [{"name": "complaint_id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "Complaint reopened"}},
                }
            },
            "/api/v1/notifications/": {
                "get": {
                    "tags": ["Notifications"],
                    "summary": "List current user's notifications and unread count",
                    "security": bearer,
                    "responses": {"200": {"description": "Notifications list"}},
                }
            },
            "/api/v1/notifications/{id}/read/": {
                "post": {
                    "tags": ["Notifications"],
                    "summary": "Mark notification as read",
                    "security": bearer,
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "Marked read"}},
                }
            },
            "/api/v1/notifications/mark-all-read/": {
                "post": {
                    "tags": ["Notifications"],
                    "summary": "Mark all notifications as read",
                    "security": bearer,
                    "responses": {"200": {"description": "All notifications marked read"}},
                }
            },
            "/api/v1/dashboard/": {
                "get": {
                    "tags": ["Dashboard & Reports"],
                    "summary": "Get role-specific dashboard KPIs and recent complaints",
                    "security": bearer,
                    "responses": {"200": {"description": "Dashboard summary"}},
                }
            },
            "/api/v1/reports/summary/": {
                "get": {
                    "tags": ["Dashboard & Reports"],
                    "summary": "Get filtered analytics summary (Admin / Dept Head)",
                    "security": bearer,
                    "responses": {"200": {"description": "Report analytics"}},
                }
            },
        },
    }


class OpenAPISchemaView(APIView):
    """Serve OpenAPI 3.0.3 JSON schema without extra third-party dependencies."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(build_openapi_spec(request))
