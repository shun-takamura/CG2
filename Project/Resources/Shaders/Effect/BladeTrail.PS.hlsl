// BladeTrail.PS.hlsl
// 刃の軌跡（BladeTrailRenderer.cpp）。振った面を光る帯で描く。
//   古さ ：新しい所ほど濃く、古い所へ (1 − age)^fadePower で消える。色も head → tail へ
//   幅   ：刃先側に明るい縁（edgeSharpness で細さ）、根元側は innerAlpha まで薄く
//   速さ ：weight（刃先の速さ）を掛ける＝振った時だけ見える
// 出力は乗算済み α（本体）／発光 RT へは光る分だけ（bloomPass）。

cbuffer BladeTrailParams : register(b0)
{
    float3 gHeadColor;
    float gIntensity;

    float3 gTailColor;
    float gAlpha;

    float gFadePower;
    float gEdgeSharpness;
    float gInnerAlpha;
    float gBloomScale;

    int gBloomPass;
    float3 gPadding0;
};

// 面（縁でない所）の濃さの倍率（縁より控えめに）
static const float kBodyAlphaScale = 0.6f;

struct PixelShaderInput
{
    float4 position : SV_POSITION;
    float age : TEXCOORD0;
    float side : TEXCOORD1;
    float weight : TEXCOORD2;
};

float4 main(PixelShaderInput input) : SV_TARGET
{
    float age = saturate(input.age);
    float side = saturate(input.side);
    float life = pow(1.0f - age, gFadePower);

    // 刃先の縁は細く明るく、面は根元へ向けて薄く
    float edge = pow(side, gEdgeSharpness);
    float body = lerp(gInnerAlpha, 1.0f, side);
    float shape = saturate(max(body * kBodyAlphaScale, edge));

    float alpha = saturate(life * input.weight * gAlpha * shape);
    float3 color = lerp(gHeadColor, gTailColor, age);
    color = lerp(color, gHeadColor, edge) * gIntensity;

    if (gBloomPass != 0)
    {
        return float4(color * alpha * gBloomScale, 0.0f);
    }
    return float4(color * alpha, alpha);
}
