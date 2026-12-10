
class Role:
    """Application roles used for Django group-based permissions."""

    ADMIN = "Admin"
    ACCOUNTANT = "Accountant"
    CASHIER = "Cashier"

    ALL = (
        ADMIN,
        ACCOUNTANT,
        CASHIER,
    )
