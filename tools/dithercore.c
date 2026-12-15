/* SPDX-License-Identifier: GPL-3.0-or-later */
/* dithercore.c - serpentine Floyd-Steinberg error diffusion in linear RGB, nearest colour by
 * CIELAB distance.  Called from dither16.py with ctypes.  out: one palette index per pixel. */
#include <math.h>
#include <string.h>
#include <stdlib.h>
static void lab(const float*c,float*o){float x=(0.4124f*c[0]+0.3576f*c[1]+0.1805f*c[2])/0.95047f,y=0.2126f*c[0]+0.7152f*c[1]+0.0722f*c[2],z=(0.0193f*c[0]+0.1192f*c[1]+0.9505f*c[2])/1.08883f;float v[3]={x,y,z},f[3];for(int k=0;k<3;k++)f[k]=v[k]>216.f/24389.f?cbrtf(v[k]):(24389.f/27.f*v[k]+16.f)/116.f;o[0]=116*f[1]-16;o[1]=500*(f[0]-f[1]);o[2]=200*(f[1]-f[2]);}
void fs(int W,int H,const float*img,const float*pal_lin,int n,float strength,unsigned char*out){
  float *e=calloc((size_t)W*H*3,sizeof(float)); float pl[64][3];
  for(int p=0;p<n;p++)lab(pal_lin+p*3,pl[p]);
  for(int y=0;y<H;y++){int dir=(y&1)?-1:1;int x0=dir>0?0:W-1;
    for(int i=0;i<W;i++){int x=x0+i*dir;float c[3],l[3];
      for(int k=0;k<3;k++){c[k]=img[(y*W+x)*3+k]+e[(y*W+x)*3+k];if(c[k]<0)c[k]=0;if(c[k]>1)c[k]=1;}
      lab(c,l);int b=0;float bd=1e30f;for(int p=0;p<n;p++){float d0=l[0]-pl[p][0],d1=l[1]-pl[p][1],d2=l[2]-pl[p][2],d=d0*d0+d1*d1+d2*d2;if(d<bd){bd=d;b=p;}}
      out[y*W+x]=b;
      for(int k=0;k<3;k++){float er=(c[k]-pal_lin[b*3+k])*strength;
        #define ADD(xx,yy,w) if((xx)>=0&&(xx)<W&&(yy)<H) e[((yy)*W+(xx))*3+k]+=er*(w);
        ADD(x+dir,y,7.f/16) ADD(x-dir,y+1,3.f/16) ADD(x,y+1,5.f/16) ADD(x+dir,y+1,1.f/16)}}}
  free(e);}
