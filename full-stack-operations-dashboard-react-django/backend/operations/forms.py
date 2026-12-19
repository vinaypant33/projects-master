"""Input validation for the API, as Django forms."""
from django import forms

from .models import Downtime, WorkOrder


class WorkOrderForm(forms.ModelForm):
    units_planned = forms.IntegerField(min_value=0, required=False)

    class Meta:
        model = WorkOrder
        fields = ["site", "team", "title", "kind", "priority", "assignee", "planned_start", "due_at",
                  "estimated_hours", "units_planned"]

    def clean_units_planned(self):
        return self.cleaned_data.get("units_planned") or 0

    def clean_estimated_hours(self):
        hours = self.cleaned_data["estimated_hours"]
        if hours <= 0:
            raise forms.ValidationError("Must be more than 0.")
        return hours


class WorkOrderUpdateForm(forms.ModelForm):
    """PATCH: only the planning fields; status changes go through transitions."""
    class Meta:
        model = WorkOrder
        fields = ["team", "title", "priority", "assignee", "due_at", "estimated_hours", "units_planned"]


class TransitionForm(forms.Form):
    action = forms.ChoiceField(choices=[(a, a) for a in ("start", "block", "unblock", "complete", "cancel", "reopen")])
    note = forms.CharField(max_length=500, required=False)
    actual_hours = forms.DecimalField(max_digits=6, decimal_places=2, min_value=0, required=False)
    units_done = forms.IntegerField(min_value=0, required=False)


class DowntimeForm(forms.ModelForm):
    class Meta:
        model = Downtime
        fields = ["site", "asset", "reason", "started_at", "ended_at"]
