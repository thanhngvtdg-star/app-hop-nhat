// ================================================================
//  CHONG PHAT LAP - Shader doi dau van tay pixel theo thoi gian thuc
//  Dung voi plugin obs-shaderfilter (exeldro) cho OBS Studio.
//  Ap len nguon video (VD: Danh Sach Video) trong muc Bo loc.
//
//  5 lop bien doi cuc nhe, chay lien tuc theo thoi gian -
//  mat nguoi khong nhan ra, nhung moi khung hinh khac nhau o muc pixel:
//    1) Hat nhieu dong doi 24 lan/giay (như nhieu cam bien camera)
//    2) Lech vi tri (drift) duoi 2 pixel, dao dong cham
//    3) Zoom "tho" quanh tam, toi da ~0.8%
//    4) Dao dong do sang ±0.8%
//    5) Lech kenh mau R/B duoi 1 pixel, dao dong
//    6) Mo dan (Fade_Black): script OBS tang/giam trong ~0.4-0.7 giay
//       quanh luc doi file o diem noi vong, che vet cat cung (v1.3.6).
//       Binh thuong = 0 (khong mo); = 1 la den het.
//  Tat ca thong so chinh duoc bang thanh truot trong OBS.
//  Cuong do tong = 0 la tat het.
// ================================================================

uniform float Intensity<
    string label = "Cuong do tong (0 = tat)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.0;
    float step = 0.05;
> = 1.0;

uniform float Grain_Amount<
    string label = "Hat nhieu dong";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 0.15;
    float step = 0.005;
> = 0.035;

uniform float Drift_Pixels<
    string label = "Lech vi tri (pixel)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 4.0;
    float step = 0.1;
> = 1.2;

uniform float Zoom_Amount<
    string label = "Zoom tho (0.008 = 0.8%)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 0.03;
    float step = 0.001;
> = 0.008;

uniform float Bright_Amount<
    string label = "Dao dong do sang";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 0.03;
    float step = 0.001;
> = 0.008;

uniform float Chroma_Pixels<
    string label = "Lech kenh mau (pixel)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.5;
    float step = 0.1;
> = 0.3;

uniform float Fade_Black<
    string label = "Mo dan (0 = binh thuong, 1 = den het)";
    string widget_type = "slider";
    float minimum = 0.0;
    float maximum = 1.0;
    float step = 0.01;
> = 0.0;

// Ham bam khong dung sin - tao so gia ngau nhien tu toa do pixel
float hash12(float2 p)
{
    float3 p3 = frac(float3(p.xyx) * 0.1031);
    p3 += dot(p3, p3.yzx + 33.33);
    return frac((p3.x + p3.y) * p3.z);
}

float4 mainImage(VertData v_in) : TARGET
{
    float t = elapsed_time;
    float k = Intensity;

    // --- 3) Zoom tho quanh tam (chi zoom vao, khong lo vien den) ---
    float zoomOsc = 0.5 + 0.5 * sin(t * 0.11);
    float s = 1.0 - Zoom_Amount * k * zoomOsc;
    float2 uv = (v_in.uv - 0.5) * s + 0.5;

    // --- 2) Lech vi tri sieu nhe (drift), 2 truc lech pha nhau ---
    float2 drift = float2(sin(t * 0.13), cos(t * 0.091)) * Drift_Pixels * k;
    uv += drift * uv_pixel_interval;

    // --- Lay mau chinh + 5) lech kenh mau R/B ---
    float4 col = image.Sample(textureSampler, uv);
    float2 ch = float2(sin(t * 0.171), cos(t * 0.149)) * Chroma_Pixels * k * uv_pixel_interval;
    col.r = image.Sample(textureSampler, uv + ch).r;
    col.b = image.Sample(textureSampler, uv - ch).b;

    // --- 4) Dao dong do sang rat nho ---
    col.rgb *= 1.0 + sin(t * 0.073) * Bright_Amount * k;

    // --- 1) Hat nhieu dong: co dinh theo pixel man hinh,
    //        thay doi 24 lan/giay giong nhieu cam bien camera that ---
    //        (v1.3.18) Quan thoi gian hat theo 1 gio: seed = floor(t*24)
    //        tang mai lam float32 mat chinh xac — sau ~12 gio live so
    //        gia tri hash rieng/khung sut tu ~2563 xuong ~123, hat tho
    //        han, lop chong lap yeu dan. fmod(t, 3600) giu seed luon
    //        nho (< 86400) nen hat giu do da dang ca ngay; chu ky lap
    //        cua hat la 1 gio nhung moi khung trong gio van khac nhau.
    float2 px = floor(v_in.uv * uv_size);
    float tg = fmod(t, 3600.0);
    float seed = floor(tg * 24.0);
    float n = hash12(px + float2(seed * 13.7, seed * 7.91));
    col.rgb += (n - 0.5) * Grain_Amount * k;

    // --- 6) Mo dan o diem noi vong (v1.3.6): script OBS tang/giam
    //        trong ~0.4-0.7 giay quanh luc doi file, che vet cat cung.
    //        Khong nhan Intensity de tat mo dan thi van mo duoc. ---
    col.rgb *= (1.0 - Fade_Black);

    return col;
}
