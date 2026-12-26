"""
Managers now record and edit sales too: add the Manager half of each who-did-it
pair, with at most one of each pair set. Existing sales keep their Admin values;
the new columns start empty.
"""

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0008_manager_created_by_admin_activity_log'),
        ('sales', '0005_sale_created_updated_by_admin'),
    ]

    operations = [
        migrations.AddField(
            model_name='sale',
            name='created_by_manager',
            field=models.ForeignKey(blank=True, help_text='The Manager who recorded this sale, if a Manager did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sales_created', to='accounts.managerprofile', verbose_name='Recorded By (Manager)'),
        ),
        migrations.AddField(
            model_name='sale',
            name='updated_by_manager',
            field=models.ForeignKey(blank=True, help_text='The Manager who last edited this sale, if a Manager did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sales_updated', to='accounts.managerprofile', verbose_name='Last Updated By (Manager)'),
        ),
        migrations.AlterField(
            model_name='sale',
            name='created_by_admin',
            field=models.ForeignKey(blank=True, help_text='The Admin who recorded this sale, if an Admin did. Empty for sales recorded before this was tracked, or if that Admin was later deleted.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sales_created', to='accounts.adminprofile', verbose_name='Recorded By (Admin)'),
        ),
        migrations.AlterField(
            model_name='sale',
            name='updated_by_admin',
            field=models.ForeignKey(blank=True, help_text='The Admin who last edited this sale, if an Admin did.', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='sales_updated', to='accounts.adminprofile', verbose_name='Last Updated By (Admin)'),
        ),
        migrations.AddConstraint(
            model_name='sale',
            constraint=models.CheckConstraint(check=models.Q(('created_by_admin__isnull', True), ('created_by_manager__isnull', True), _connector='OR'), name='sale_created_by_one_role'),
        ),
        migrations.AddConstraint(
            model_name='sale',
            constraint=models.CheckConstraint(check=models.Q(('updated_by_admin__isnull', True), ('updated_by_manager__isnull', True), _connector='OR'), name='sale_updated_by_one_role'),
        ),
    ]
