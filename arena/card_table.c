/* Copyright (c) 2026 Athena Decision Systems SAS.
 *
 * Estimates the numbers of the card table (arena/card_table.py), by the cells that hrules.c reads (card_table.h): each
 * play of an arena bot raises the cells of the card it chose and lowers those of the cards it passed over (a softmax
 * choice, Adagrad steps), and the numbers are averaged over the last pass.  Cards that play the same count as one.
 */
#include <stdint.h>
typedef uint64_t Cards;
#define BIT(c) (1ULL << (c))
#define SUIT(s) (0x1FFFULL << (13 * (s)))
#define HEARTS SUIT(2)
#define ABOVE(c) (~((2ULL << (c)) - 1))
#define BELOW(c) (BIT(c) - 1)
#define COUNT(m) __builtin_popcountll(m)
#define LOW(m) __builtin_ctzll(m)
#include "card_table.h"

/* A position as arena/card_table.py writes it: hand, left, trick, n, top, winner, points taken by the four, card, game. */
typedef struct {
    Seen seen;
    int played, count, card[13], reads[13], cell[13][9];
    double sum[13], weight[13], all, chosen; /* e to the sum, over the highest; of every card, and of the one played */
} Choice;

/* Two cards with nothing between them in the others' hands or on the table play the same, the queen of spades aside. */
static int same(const Seen *v, int a, int b) {
    int low = a < b ? a : b, high = a < b ? b : a;
    if (low == high) return 1;
    return low / 13 == high / 13 && low != 49 && high != 49 &&
           !(BELOW(high) & ABOVE(low) & ((v->left & ~v->hand) | v->trick));
}

static void look(Choice *it, const int64_t *row, const double *number) {
    int taken[4] = {(int)row[6], (int)row[7], (int)row[8], (int)row[9]};
    see(&it->seen, row[0], row[1], row[2], (int)row[3], (int)row[4], (int)row[5], 0, taken);
    it->played = (int)row[10], it->count = 0, it->all = it->chosen = 0;
    double most = -1e9;
    for (Cards of = it->seen.legal; of; of &= of - 1) {
        int i = it->count++, c = it->card[i] = LOW(of);
        it->reads[i] = cells(&it->seen, c, it->cell[i]), it->sum[i] = 0;
        for (int j = 0; j < it->reads[i]; j++) it->sum[i] += number[it->cell[i][j]];
        if (it->sum[i] > most) most = it->sum[i];
    }
    for (int i = 0; i < it->count; i++) {
        it->all += it->weight[i] = __builtin_exp(it->sum[i] - most);
        if (same(&it->seen, it->card[i], it->played)) it->chosen += it->weight[i];
    }
}

/* One pass over the rows in this order; `total` adds up the numbers after every 64th. */
void fit(const int64_t *rows, int64_t width, const int64_t *order, int64_t count, double *number, double *steps,
         double rate, double *total) {
    for (int64_t q = 0; q < count; q++) {
        Choice it;
        look(&it, rows + width * order[q], number);
        for (int i = 0; i < it.count; i++) {
            double wanted = same(&it.seen, it.card[i], it.played) ? it.weight[i] / it.chosen : 0;
            double by = wanted - it.weight[i] / it.all;
            if (by > -1e-4 && by < 1e-4) continue;
            for (int j = 0; j < it.reads[i]; j++) {
                int cell = it.cell[i][j];
                steps[cell] += by * by;
                number[cell] += rate * by / __builtin_sqrt(steps[cell] + 1);
            }
        }
        if (q % 64 == 0)
            for (int cell = 0; cell < CELLS; cell++) total[cell] += number[cell];
    }
}

/* Leading, following and throwing: how many choices, and how many where the highest sum is the card played. */
void test(const int64_t *rows, int64_t width, int64_t count, const double *number, int64_t *hits) {
    for (int64_t q = 0; q < count; q++) {
        Choice it;
        look(&it, rows + width * q, number);
        int best = 0;
        for (int i = 1; i < it.count; i++)
            if (it.sum[i] > it.sum[best]) best = i;
        hits[2 * it.seen.lead_mode]++;
        hits[2 * it.seen.lead_mode + 1] += same(&it.seen, it.card[best], it.played);
    }
}
