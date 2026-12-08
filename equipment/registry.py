from datetime import timedelta

from django.core.paginator import Paginator
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.utils import timezone

from .forms import RegistryFilterForm
from .models import Equipment, EquipmentStatus, StatusChange


PAGE_SIZE = 25


def registry_context(query):
    equipment = Equipment.objects.all()
    filters = RegistryFilterForm(query, equipment=equipment)
    filters.is_valid()
    criteria = {name: value for name, value in filters.cleaned_data.items() if value}

    summary = equipment.aggregate(
        total=Count("pk"),
        working=Count("pk", filter=Q(status=EquipmentStatus.WORKING)),
        broken=Count("pk", filter=Q(status=EquipmentStatus.BROKEN)),
    )
    search = criteria.pop("q", "")
    matches = equipment.filter(**criteria)
    if search:
        matches = matches.filter(search_text__contains=search.casefold())

    issue_queue = criteria.get("status") == EquipmentStatus.BROKEN
    matches = matches.defer("search_text")
    matches = _issue_queue(matches) if issue_queue else matches.order_by("-pk")

    return {
        "summary": summary,
        "issue_queue": issue_queue,
        "recent_issue_cutoff": timezone.now() - timedelta(minutes=1) if issue_queue else None,
        "filters": filters,
        "active_filter_count": len(criteria),
        "page": Paginator(matches, PAGE_SIZE).get_page(query.get("page")),
    }


def _issue_queue(matches):
    latest_issue = StatusChange.objects.filter(
        equipment_id=OuterRef("pk"), new_status=EquipmentStatus.BROKEN
    ).order_by("-changed_at", "-pk")
    return matches.annotate(
        issue_started_at=Subquery(latest_issue.values("changed_at")[:1]),
        issue_comment=Subquery(latest_issue.values("comment")[:1]),
    ).order_by(F("issue_started_at").asc(nulls_last=True), "pk")
