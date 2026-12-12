from prisma import Client
from datetime import datetime, timezone

# Prisma Client instance
prisma = Client()

def get_prisma():
    """Get Prisma client instance."""
    return prisma

# Helper function to check if complaint is overdue
def is_overdue(complaint) -> bool:
    if complaint.status in ["Resolved", "Rejected"]:
        return False
    if complaint.resolved_at:
        return False
    if complaint.created_at:
        now = datetime.now(timezone.utc)
        created = complaint.created_at if complaint.created_at.tzinfo else complaint.created_at.replace(tzinfo=timezone.utc)
        delta = now - created
        return delta.days > 7
    return False

# Database connection management for FastAPI
async def connect_db():
    """Connect to database."""
    await prisma.connect()

async def disconnect_db():
    """Disconnect from database."""
    await prisma.disconnect()
