import pytest

from annotation.models import (
    AnnotationEvent,
    BaseAnnotation,
    LabelAnnotation,
)


@pytest.mark.django_db
def test_delete_soft_deletes_and_keeps_event_resolvable(
    sample_problem, label_annotation_by_annotator, annotator
):
    annotation = label_annotation_by_annotator
    event = AnnotationEvent.objects.get(
        annotation=annotation, action=AnnotationEvent.Action.CREATED
    )

    # .delete() is a soft delete.
    annotation.delete()

    assert not LabelAnnotation.objects.filter(pk=annotation.pk).exists()
    assert not BaseAnnotation.objects.filter(pk=annotation.pk).exists()
    soft_deleted = LabelAnnotation.all_objects.get(pk=annotation.pk)
    assert soft_deleted.deleted_at is not None

    event.refresh_from_db()
    # annotation_id is still resolvable.
    assert event.annotation_id == annotation.pk
    assert event.annotation.pk == annotation.pk
    assert event.annotation.kind == "label"


@pytest.mark.django_db
def test_soft_deleted_annotation_still_counts_as_removed_for_status(
    sample_problem, kb_annotation_by_annotator
):
    """A soft-deleted annotation no longer makes a problem silver."""
    from problem.models import Problem

    kb_annotation_by_annotator.problem = sample_problem
    kb_annotation_by_annotator.save()
    assert sample_problem.status == Problem.Status.SILVER

    kb_annotation_by_annotator.delete()
    assert sample_problem.status == Problem.Status.BRONZE


@pytest.mark.django_db
def test_is_created_by_user(label_annotation_by_annotator, annotator, visitor):
    assert label_annotation_by_annotator.is_created_by_user(annotator) is True
    assert label_annotation_by_annotator.is_created_by_user(visitor) is False
