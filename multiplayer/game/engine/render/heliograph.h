#ifndef SUNSKIP_HELIOGRAPH_H
#define SUNSKIP_HELIOGRAPH_H
#include <stdint.h>

/* All lengths are bytes. Use disjoint buffers, initialized per core/README.md.
 * Validate a mesh before reuse. XRGB color precedes reciprocal depth in frame. */
uint64_t helio_validate(uint8_t *mesh, uint64_t mlen);
uint64_t helio_draw(uint8_t *frame, uint64_t flen, uint8_t *cache, uint64_t clen,
                    uint8_t *mesh, uint64_t mlen);
uint64_t helio_twice(uint8_t *out, uint64_t olen, uint8_t *frame, uint64_t flen,
                     uint64_t spec);
#endif
