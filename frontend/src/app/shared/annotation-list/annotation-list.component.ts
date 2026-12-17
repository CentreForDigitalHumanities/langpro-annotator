import { Component, computed, signal, ChangeDetectionStrategy, input, Signal, WritableSignal } from "@angular/core";
import { CommonModule } from "@angular/common";
import { FontAwesomeModule } from "@fortawesome/angular-fontawesome";
import { faPlus, faMinus, faBook, faTag, faPen, faCircleCheck } from "@fortawesome/free-solid-svg-icons";

import {
    AnnotationEvent,
    KB_RELATIONSHIP_SYMBOLS,
    AnnotationEventRecord,
    KnowledgeBaseItem,
    AnnotationKind,
    AnnotationEventKind,
    ProblemStatus
} from "@/types";
import { RouterModule } from "@angular/router";
import { FilterCheckboxComponent } from "./filter-checkbox/filter-checkbox.component";
import { StatusBadgeComponent } from "@/annotate/annotation-input/problem-details/status-badge/status-badge.component";

@Component({
    selector: "la-annotation-list",
    standalone: true,
    imports: [CommonModule, FontAwesomeModule, RouterModule, FilterCheckboxComponent, StatusBadgeComponent],
    templateUrl: "./annotation-list.component.html",
    changeDetection: ChangeDetectionStrategy.Eager,
    styleUrl: "./annotation-list.component.scss",
})
export class AnnotationListComponent {
    public showProblemLinks = input.required<boolean>();
    public annotations = input.required<AnnotationEvent[]>();

    public readonly show: Record<AnnotationEventKind | AnnotationKind, WritableSignal<boolean>> = {
        created: signal(true),
        updated: signal(true),
        removed: signal(true),
        label: signal(true),
        knowledgeBase: signal(true),
        status: signal(true),
    };

    private sortedEvents = computed(() => this.annotations()
        .map((event): AnnotationEventRecord => {
            return {
                ...event,
                description: getEventDescription(event),
            };

        })
        .sort((a, b) => a.timestamp < b.timestamp ? 1 : -1)
    );

    public filteredEvents = computed(() => {
        const events = this.sortedEvents();
        if (events === null) {
            return null;
        }
        return events.filter((event) => this.isEventShown(event));
    });

    public totalCount = computed(() => this.annotations()?.length ?? 0);

    public faPlus = faPlus;
    public faMinus = faMinus;
    public faPen = faPen;
    public faCircleCheck = faCircleCheck;
    public faBook = faBook;
    public faTag = faTag;

    ProblemStatus = ProblemStatus;

    private isEventShown(event: AnnotationEventRecord): boolean {
        return this.show[event.eventKind]() && this.show[event.annotationKind]();
    }

}

function getEventDescription(event: AnnotationEvent): string {
    const state = event.eventKind === "removed"
        ? event.beforeState
        : event.afterState;

    if (!state) {
        return "Unknown";
    }

    switch (event.annotationKind) {
        case "knowledgeBase": {
            const item = state as KnowledgeBaseItem;
            const { relationship, entity1, entity2 } = item;
            const symbol = KB_RELATIONSHIP_SYMBOLS[relationship];
            return `${entity1} ${symbol} ${entity2}`;
        }
        case "label":
            return "label" in state ? state.label : "Unknown label";
        case "status":
            return "gold" in state ? (state.gold ? "Gold" : "Not Gold") : "Unknown status";
    }
}


