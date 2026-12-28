from odoo import api, fields, models


class Legacy(models.Model):
    _name = "acme.legacy"
    _columns = {}
    _sql_constraints = [
        ("name_uniq", "unique(name)", "Name must be unique"),
    ]

    name = fields.Char()
    groups_id = fields.Many2many("res.groups")
    track_visibility = "onchange"

    @api.multi
    def name_get(self):
        return []

    def _name_search(self, name):
        return []

    def check_groups(self):
        return self.env.user.user_has_groups("base.group_user")
