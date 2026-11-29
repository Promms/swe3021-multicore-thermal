/* Pointer chase over a random cycle of 64 B lines.
 *
 * Usage: pchase <footprint bytes> <loads> [bank]
 * With bank in 0..15, only lines whose address bits [6,10) equal bank are
 * used, so every load goes to that LLC bank (virtual = physical bits [6,12)
 * in SE mode, since pages are 4 KiB). Prints the number of loads.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    size_t bytes = argc > 1 ? strtoul(argv[1], 0, 0) : 1 << 20;
    long loads = argc > 2 ? strtol(argv[2], 0, 0) : 100000;
    int bank = argc > 3 ? atoi(argv[3]) : -1;

    char *buf = aligned_alloc(4096, bytes);
    size_t n = 0, lines = bytes / 64;
    size_t *idx = malloc(lines * sizeof *idx);
    for (size_t i = 0; i < lines; i++)
        if (bank < 0 || (int)(i % 16) == bank)
            idx[n++] = i;

    srand(1);
    for (size_t i = n - 1; i > 0; i--) {
        size_t j = (size_t)rand() % (i + 1), t = idx[i];
        idx[i] = idx[j];
        idx[j] = t;
    }
    for (size_t i = 0; i < n; i++)
        *(void **)(buf + idx[i] * 64) = buf + idx[(i + 1) % n] * 64;

    void **p = (void **)(buf + idx[0] * 64);
    for (size_t i = 0; i < n; i++)   /* warm the caches */
        p = *p;
    for (long i = 0; i < loads; i++)
        p = *p;
    printf("loads %ld lines %zu end %p\n", loads, n, (void *)p);
    return 0;
}
