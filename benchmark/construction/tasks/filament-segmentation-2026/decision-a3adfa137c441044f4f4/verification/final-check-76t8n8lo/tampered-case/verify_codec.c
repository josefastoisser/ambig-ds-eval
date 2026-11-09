/* Verification harness for the frozen upstream COCO C implementation. */
#include <stdio.h>
#include <stdlib.h>
#include "sources/maskApi.h"
int main(void) {
  unsigned long k,h,w;
  while(scanf("%lu %lu %lu",&k,&h,&w)==3) {
    double *xy=malloc(2*k*sizeof(double));
    for(unsigned long i=0;i<2*k;i++) if(scanf("%lf",xy+i)!=1) return 2;
    RLE r; rleFrPoly(&r,xy,k,h,w); char *s=rleToString(&r);
    printf("%s\n",s); free(s);rleFree(&r);free(xy);
  }
  return 0;
}
