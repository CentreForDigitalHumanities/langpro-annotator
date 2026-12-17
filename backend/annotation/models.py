from django.conf import settings
from django.db import models
from django.utils import timezone

from problem.models import KnowledgeBaseItem, Problem, Sentence


class AnnotationSession(models.Model):
    """
    Represents a session of annotations.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Session {self.pk} by {self.user.username} at {self.created_at}"


class SentenceAnnotation(models.Model):
    session = models.ForeignKey(
        AnnotationSession,
        on_delete=models.CASCADE,
        related_name="sentence_annotations",
    )

    sentence = models.ForeignKey(
        Sentence,
        on_delete=models.CASCADE,
        related_name="annotations",
    )

    text = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)


class ProblemAnnotation(models.Model):
    session = models.OneToOneField(
        AnnotationSession,
        on_delete=models.CASCADE,
        related_name="problem_annotation",
    )

    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name="problem_annotations",
    )

    entailment_label = models.CharField(
        max_length=255,
        choices=Problem.EntailmentLabel.choices,
        default=Problem.EntailmentLabel.UNKNOWN,
    )

    created_at = models.DateTimeField(auto_now_add=True)


class ActiveAnnotationManager(models.Manager):
    """Default manager for annotations: only returns non-deleted annotations."""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class BaseAnnotation(models.Model):
    """
    Concrete base class for annotation subclasses.

    Annotations are soft-deleted, so references do not break.
    """

    ANNOTATION_KINDS = {
        "labelannotation": "label",
        "knowledgebaseannotation": "knowledgeBase",
        "statusannotation": "status",
    }

    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name="annotations",
    )

    notes = models.TextField(
        blank=True,
        help_text="Optional notes explaining why this annotation was added or removed.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # By default, only get active (non-deleted) annotations.
    objects = ActiveAnnotationManager()
    # Access to all annotations, including soft-deleted ones.
    all_objects = models.Manager()

    @property
    def kind(self) -> str:
        """The annotation kind, derived from the subclass table."""
        return next(
            (
                kind
                for subclass, kind in self.ANNOTATION_KINDS.items()
                if hasattr(self, subclass)
            ),
            "unknown",
        )

    def delete(self, using=None, keep_parents=False):
        """Soft-delete by default. Use hard_delete() to remove the row."""
        self.soft_delete()

    def soft_delete(self) -> None:
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def hard_delete(self, using=None, keep_parents=False):
        """Permanently remove the annotation row (and its subclass row)."""
        super().delete(using=using, keep_parents=keep_parents)

    def is_created_by_user(self, user) -> bool:
        """Check if this annotation was created by the given user."""
        created_event = (
            AnnotationEvent.objects.filter(
                annotation=self,
                action=AnnotationEvent.Action.CREATED,
            )
            .order_by("-occurred_at")
            .first()
        )
        return created_event is not None and created_event.actor == user


class KnowledgeBaseAnnotation(KnowledgeBaseItem, BaseAnnotation):
    """Marks the current attachment of a knowledge base item to a problem."""

    def __str__(self):
        return f"KB Annotation ({self.entity1} {self.relationship} {self.entity2}) on Problem {self.problem.pk}"


class Label(models.Model):
    text = models.CharField(max_length=255)
    description = models.TextField(
        help_text="A detailed description of the label, indicating when it should be used."
    )

    class Meta:
        ordering = ["text"]

    def __str__(self):
        return self.text


class LabelAnnotation(BaseAnnotation):
    """Marks the current attachment of a label to a problem."""

    label = models.ForeignKey(
        Label,
        on_delete=models.CASCADE,
        related_name="label_annotations",
    )

    class Meta:
        indexes = [
            models.Index(fields=["label"]),
        ]
        permissions = [
            (
                "delete_own_labelannotation",
                "Can remove own label annotation from problems",
            ),
            (
                "delete_any_labelannotation",
                "Can remove any label annotation from problems",
            ),
        ]

    def __str__(self):
        return f"Label '{self.label.text}' on Problem {self.problem.pk}"


class StatusAnnotation(BaseAnnotation):
    """Records the current status of a problem."""

    gold = models.BooleanField()


class AnnotationEvent(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "Created"
        UPDATED = "updated", "Updated"
        REMOVED = "removed", "Removed"

    session = models.ForeignKey(
        AnnotationSession,
        on_delete=models.CASCADE,
        related_name="annotation_events",
        help_text="Groups annotations that were performed in the same operation.",
    )
    problem = models.ForeignKey(
        Problem,
        on_delete=models.CASCADE,
        related_name="annotation_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="annotation_events",
    )
    annotation = models.ForeignKey(
        BaseAnnotation,
        on_delete=models.CASCADE,
        related_name="events",
        help_text="The annotation (KnowledgeBaseAnnotation or LabelAnnotation) this event refers to, if applicable.",
    )
    action = models.CharField(max_length=16, choices=Action.choices)
    occurred_at = models.DateTimeField(default=timezone.now)
    before_state = models.JSONField(null=True, blank=True)
    after_state = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        indexes = [
            models.Index(fields=["problem", "occurred_at"]),
        ]
