"""Deterministic active-slot generation; no array position defines identity."""

from isc.core.models import ImageType, SetInstance, SlotId, Template


def effective_count(instance: SetInstance, image_type: ImageType) -> int:
    return instance.repeat_counts.get(image_type.id, image_type.cardinality.default_count)


def generate_slots(instance: SetInstance, template: Template) -> tuple[SlotId, ...]:
    slots = []
    for image_type in sorted(template.image_types, key=lambda item: item.id):
        count = effective_count(instance, image_type)
        card = image_type.cardinality
        if not card.minimum <= count <= card.maximum or card.index_origin < 0:
            raise ValueError(f"Invalid count/origin for {instance.id}/{image_type.id}")
        slots.extend(
            SlotId(instance.id, image_type.id, index)
            for index in range(card.index_origin, card.index_origin + count)
        )
    return tuple(slots)
