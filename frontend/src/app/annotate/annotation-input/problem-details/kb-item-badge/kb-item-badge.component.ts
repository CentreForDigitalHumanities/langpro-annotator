import { KnowledgeBaseRelationship, KnowledgeBaseItem } from '@/types';
import { Component, computed, input, ChangeDetectionStrategy } from '@angular/core';

const RELATION_SYMBOL_MAP: Record<KnowledgeBaseRelationship, string> = {
    [KnowledgeBaseRelationship.EQUAL]: '≡',
    [KnowledgeBaseRelationship.SUBSET]: '⊑',
    [KnowledgeBaseRelationship.DISJOINT]: '∥',
};

const RELATION_COLOR_MAP: Record<KnowledgeBaseRelationship, string> = {
    [KnowledgeBaseRelationship.EQUAL]: 'bg-primary',
    [KnowledgeBaseRelationship.SUBSET]: 'bg-success',
    [KnowledgeBaseRelationship.DISJOINT]: 'bg-danger',
};

const RELATION_WORDNET_CLASS_MAP: Record<KnowledgeBaseRelationship, string> = {
    [KnowledgeBaseRelationship.EQUAL]: 'kb-item-wordnet kb-item-equal',
    [KnowledgeBaseRelationship.SUBSET]: 'kb-item-wordnet kb-item-subset',
    [KnowledgeBaseRelationship.DISJOINT]: 'kb-item-wordnet kb-item-disjoint',
};

@Component({
    selector: 'la-kb-item-badge',
    templateUrl: './kb-item-badge.component.html',
    changeDetection: ChangeDetectionStrategy.Eager,
    styleUrl: './kb-item-badge.component.scss'
})
export class KbItemBadgeComponent {
    public readonly usedKbItem = input.required<KnowledgeBaseItem>();
    public readonly isUserAdded = input<boolean>(false);

    public relationSymbol = computed(() => RELATION_SYMBOL_MAP[this.usedKbItem().relationship]);

    public badgeClass = computed(() => {
        const relationship = this.usedKbItem().relationship;
        if (this.isUserAdded()) {
            return `label-pill ${RELATION_COLOR_MAP[relationship]} kb-item-user fw-bold`;
        }
        return `label-pill ${RELATION_WORDNET_CLASS_MAP[relationship]} fw-bold`;
    });

    public badgeTitle = computed(() =>
        this.isUserAdded() ? 'User-added KB item' : 'Wordnet/LangPro KB item'
    );

    public originLabel = computed(() =>
        this.isUserAdded() ? 'user-added' : 'Wordnet/LangPro'
    );
}
