from django.core.paginator import Paginator
from django.db.models import Count, Q

from .forms import RegistryFilterForm
from .models import Equipment, EquipmentStatus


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

    return {
        "summary": summary,
        "filters": filters,
        "active_filter_count": len(criteria),
        "page": Paginator(matches.defer("search_text").order_by("-pk"), PAGE_SIZE).get_page(
            query.get("page")
        ),
    }
