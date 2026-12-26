"""
Staff now manage inventory too: add the Staff column of each who-did-it group on
product and stock_movement, and widen the at-most-one checks (same names) to
cover it. Existing rows keep their values; the new columns start empty.
"""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('employees', '0006_staff_created_by_admin_manager_timestamps'),
        ('inventory', '0004_product_role_fks_stock_movement'),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name='product',
            name='product_created_by_one_role',
        ),
        migrations.RemoveConstraint(
            model_name='product',
            name='product_updated_by_one_role',
        ),
        migrations.RemoveConstraint(
            model_name='stockmovement',
            name='stock_movement_one_role',
        ),
        migrations.AddField(
            model_name='product',
            name='created_by_staff',
            field=models.ForeignKey(blank=True, help_text='The Staff member who added this product, if one did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='products_created', to='employees.staff', verbose_name='Created By (Staff)'),
        ),
        migrations.AddField(
            model_name='product',
            name='updated_by_staff',
            field=models.ForeignKey(blank=True, help_text='The Staff member who last edited this product, if one did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='products_updated', to='employees.staff', verbose_name='Last Updated By (Staff)'),
        ),
        migrations.AddField(
            model_name='stockmovement',
            name='staff',
            field=models.ForeignKey(blank=True, help_text='The Staff member who made this change, if one did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_movements', to='employees.staff', verbose_name='Staff'),
        ),
        migrations.AddConstraint(
            model_name='product',
            constraint=models.CheckConstraint(check=models.Q(models.Q(('created_by_admin__isnull', True), ('created_by_manager__isnull', True)), models.Q(('created_by_admin__isnull', True), ('created_by_staff__isnull', True)), models.Q(('created_by_manager__isnull', True), ('created_by_staff__isnull', True)), _connector='OR'), name='product_created_by_one_role'),
        ),
        migrations.AddConstraint(
            model_name='product',
            constraint=models.CheckConstraint(check=models.Q(models.Q(('updated_by_admin__isnull', True), ('updated_by_manager__isnull', True)), models.Q(('updated_by_admin__isnull', True), ('updated_by_staff__isnull', True)), models.Q(('updated_by_manager__isnull', True), ('updated_by_staff__isnull', True)), _connector='OR'), name='product_updated_by_one_role'),
        ),
        migrations.AddConstraint(
            model_name='stockmovement',
            constraint=models.CheckConstraint(check=models.Q(models.Q(('admin__isnull', True), ('manager__isnull', True)), models.Q(('admin__isnull', True), ('staff__isnull', True)), models.Q(('manager__isnull', True), ('staff__isnull', True)), _connector='OR'), name='stock_movement_one_role'),
        ),
    ]
