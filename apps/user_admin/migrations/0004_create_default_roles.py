from django.db import migrations


ROLE_NAMES = ("Admin", "Accountant", "Cashier")
ROLES_WITH_DISCOUNT_LIMIT = ("Accountant", "Cashier")


def create_default_roles(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    RolePolicy = apps.get_model("user_admin", "RolePolicy")

    for name in ROLE_NAMES:
        group, _ = Group.objects.get_or_create(name=name)
        if name in ROLES_WITH_DISCOUNT_LIMIT:
            RolePolicy.objects.get_or_create(group=group)


class Migration(migrations.Migration):
    dependencies = [
        ("user_admin", "0003_rolepolicy"),
    ]

    operations = [
        migrations.RunPython(create_default_roles, migrations.RunPython.noop),
    ]