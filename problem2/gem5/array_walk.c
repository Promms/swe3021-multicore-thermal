/* Read one byte per 64 B line of a <bytes>-sized array, <passes> times. */
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    long bytes = argc > 1 ? atol(argv[1]) : 32768;
    long passes = argc > 2 ? atol(argv[2]) : 100;
    volatile char *a = calloc(bytes, 1);
    long sum = 0;
    for (long p = 0; p < passes; p++)
        for (long i = 0; i < bytes; i += 64)
            sum += a[i];
    printf("done %ld\n", sum);
    return 0;
}
