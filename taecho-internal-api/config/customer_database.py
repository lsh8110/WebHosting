import os

CUSTOMER_DATABASE = {
    "ENGINE": "django.db.backends.mysql",
    "HOST": os.environ["CUSTOMER_DB_HOST"],
    "PORT": os.environ.get("CUSTOMER_DB_PORT", "3306"),
    "NAME": os.environ["CUSTOMER_DB_NAME"],
    "USER": os.environ["CUSTOMER_DB_USER"],
    "PASSWORD": os.environ["CUSTOMER_DB_PASSWORD"],
    "OPTIONS": {"charset": "utf8mb4"},
}
