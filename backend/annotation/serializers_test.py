import pytest
from typing import Any

from django.contrib.auth.models import Permission
from rest_framework.test import APIRequestFactory

from annotation.models import AnnotationEvent
from annotation.serializers import (
    AnnotationEventSerializer,
    KnowledgeBaseAnnotationSerializer,
    LabelSerializer,
    LabelAnnotationSerializer,
    SaveLabelsInputSerializer,
)


@pytest.mark.django_db
def test_invalid_kb_item_id(sample_problem):
    """Test that a non-existent kbItem ID is invalid."""
    data = {
        "id": 9999,
        "relationship": "equal",
        "entity1": "e1",
        "entity2": "e2",
        "problem": sample_problem.pk,
    }
    serializer = KnowledgeBaseAnnotationSerializer(data=data)
    assert not serializer.is_valid()
    assert "id" in serializer.errors


@pytest.mark.django_db
def test_valid_kb_annotation_data(sample_problem):
    """Test that valid KB annotation data is accepted."""
    data = {
        "relationship": "equal",
        "entity1": "cat",
        "entity2": "feline",
        "problem": sample_problem.pk,
    }
    serializer = KnowledgeBaseAnnotationSerializer(data=data)
    assert serializer.is_valid(), serializer.errors


@pytest.mark.django_db
def test_kb_annotation_update(kb_annotation_by_annotator):
    """Test updating an existing KB annotation."""
    serializer = KnowledgeBaseAnnotationSerializer(kb_annotation_by_annotator)
    updated_data = {
        "entity1": "updated_e1",
        "entity2": "updated_e2",
        "relationship": "subset",
    }

    updated = serializer.update(kb_annotation_by_annotator, updated_data)

    assert updated.entity1 == updated_data["entity1"]
    assert updated.entity2 == updated_data["entity2"]
    assert updated.relationship == updated_data["relationship"]


@pytest.mark.django_db
def test_kb_annotation_get_removable_with_permission(kb_annotation_by_annotator, annotator):
    """Test that get_removable returns True when user has permission."""
    permission = Permission.objects.get(
        codename="change_knowledgebaseannotation", content_type__app_label="annotation"
    )
    annotator.user_permissions.add(permission)
    annotator.refresh_from_db()

    factory = APIRequestFactory()
    request = factory.get("/")
    request.user = annotator

    serializer = KnowledgeBaseAnnotationSerializer(
        kb_annotation_by_annotator, context={"user": request.user}
    )
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is True


@pytest.mark.django_db
def test_kb_annotation_get_removable_without_permission(kb_annotation_by_annotator, visitor):
    """Test that get_removable returns False when user lacks permission."""
    factory = APIRequestFactory()
    request = factory.get("/")
    request.user = visitor

    serializer = KnowledgeBaseAnnotationSerializer(
        kb_annotation_by_annotator, context={"user": request.user}
    )
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is False


@pytest.mark.django_db
def test_label_serialization(sample_label):
    """Test serializing a label."""
    serializer = LabelSerializer(sample_label)
    data: dict[str, Any] = serializer.data  # type: ignore

    assert data["id"] == sample_label.pk
    assert data["text"] == sample_label.text
    assert data["description"] == sample_label.description


@pytest.mark.django_db
def test_label_annotation_serialization(label_annotation_by_annotator):
    """Test serializing a label annotation."""
    creator_event = AnnotationEvent.objects.get(
        annotation=label_annotation_by_annotator,
        action=AnnotationEvent.Action.CREATED,
    )
    serializer = LabelAnnotationSerializer(
        label_annotation_by_annotator, context={"user": creator_event.actor}
    )
    data: dict[str, Any] = serializer.data  # type: ignore

    assert data["id"] == label_annotation_by_annotator.pk
    assert data["label"]["text"] == label_annotation_by_annotator.label.text
    assert data["attachedByCurrentUser"] is True

@pytest.mark.django_db
def test_annotation_event_serializer_derives_kind_and_id(
    kb_annotation_by_annotator, label_annotation_by_annotator
):
    """The annotation kind linked to the event is derived from the annotation."""
    events = AnnotationEvent.objects.select_related(
        "annotation__labelannotation", "annotation__knowledgebaseannotation"
    )
    data = AnnotationEventSerializer(events, many=True).data
    annotationId2Event = {event["annotationId"]: event for event in data}

    kb_event = annotationId2Event[kb_annotation_by_annotator.pk]
    label_event = annotationId2Event[label_annotation_by_annotator.pk]
    assert kb_event["annotationKind"] == "knowledgeBase"
    assert label_event["annotationKind"] == "label"

@pytest.mark.django_db
def test_label_annotation_attached_by_different_user(label_annotation_by_annotator, visitor):
    """Test attachedByCurrentUser is False for different user."""
    serializer = LabelAnnotationSerializer(label_annotation_by_annotator, context={"user": visitor})
    data: dict[str, Any] = serializer.data  # type: ignore

    assert data["attachedByCurrentUser"] is False


@pytest.mark.django_db
def test_label_annotation_removable_by_creator(label_annotation_by_annotator, annotator):
    """Test that creator can remove their own annotation with proper permission."""
    perm = Permission.objects.get(codename="delete_own_labelannotation")
    annotator.user_permissions.add(perm)

    serializer = LabelAnnotationSerializer(
        label_annotation_by_annotator, context={"user": annotator}
    )
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is True


@pytest.mark.django_db
def test_label_annotation_not_removable_by_non_creator(
    label_annotation_by_annotator, annotator, master_annotator, master_annotator_session
):
    """Test that a regular Annotator user cannot remove annotation they did not create."""
    perm = Permission.objects.get(codename="delete_own_labelannotation")
    annotator.user_permissions.add(perm)

    # Change the creator of the label annotation to the master annotator by modifying the AnnotationEvent.
    creation_event = AnnotationEvent.objects.get(
        annotation=label_annotation_by_annotator,
        action=AnnotationEvent.Action.CREATED,
    )

    creation_event.actor = master_annotator
    creation_event.session = master_annotator_session
    creation_event.save()

    serializer = LabelAnnotationSerializer(
        label_annotation_by_annotator, context={"user": annotator}
    )
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is False


@pytest.mark.django_db
def test_label_annotation_removable_by_master(label_annotation_by_annotator, master_annotator):
    """Test that master annotator can remove any annotation."""
    serializer = LabelAnnotationSerializer(
        label_annotation_by_annotator, context={"user": master_annotator}
    )
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is True


@pytest.mark.django_db
def test_label_annotation_not_removable_without_permission(label_annotation_by_annotator, visitor):
    """Test that user without permission cannot remove annotation."""
    serializer = LabelAnnotationSerializer(label_annotation_by_annotator, context={"user": visitor})
    data: dict[str, Any] = serializer.data  # type: ignore
    assert data["removable"] is False


@pytest.mark.django_db
def test_save_labels_input_valid(sample_problem, sample_label):
    """Test valid save labels input data."""
    data = {
        "problemId": sample_problem.pk,
        "selectedLabels": [{"id": sample_label.pk}],
    }
    serializer = SaveLabelsInputSerializer(data=data)
    assert serializer.is_valid(), serializer.errors


@pytest.mark.django_db
def test_save_labels_input_empty_labels(sample_problem):
    """Test save labels input with empty label list."""
    data = {
        "problemId": sample_problem.pk,
        "selectedLabels": [],
    }
    serializer = SaveLabelsInputSerializer(data=data)
    assert serializer.is_valid()


@pytest.mark.django_db
def test_save_labels_input_invalid_problem():
    """Test that non-existent problem ID is invalid."""
    data = {
        "problemId": 9999,
        "selectedLabels": [],
    }
    serializer = SaveLabelsInputSerializer(data=data)
    assert not serializer.is_valid()
    assert "problemId" in serializer.errors
