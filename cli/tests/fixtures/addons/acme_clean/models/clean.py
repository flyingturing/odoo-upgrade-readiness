from odoo import fields, models


class Clean(models.Model):
    _name = "acme.clean"
    _description = "Clean module with no heuristic hits"

    name = fields.Char()
    group_ids = fields.Many2many("res.groups")
