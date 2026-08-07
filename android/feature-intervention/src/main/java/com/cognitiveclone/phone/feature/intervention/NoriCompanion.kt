package com.cognitiveclone.phone.feature.intervention

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.res.imageResource
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

enum class NoriAnimationMode { BREATHING, CALM_SINGING, ROCK_BAND }

/** These map one-to-one to the dashboard sprite: calm, alert, concerned, relieved. */
enum class NoriExpression { CALM, ATTENTIVE, CONCERNED, RELIEVED }

/**
 * The character pixels come from the desktop dashboard's canonical
 * `public/pip-sprite.png`; Gradle copies that exact file into this module.
 * Android only adds motion around the selected sprite quadrant, so Nori's
 * design can no longer drift between desktop and phone.
 */
@Composable
fun NoriCompanion(
    mode: NoriAnimationMode,
    breathScale: Float = 1f,
    expression: NoriExpression = when (mode) {
        NoriAnimationMode.BREATHING -> NoriExpression.CALM
        NoriAnimationMode.CALM_SINGING -> NoriExpression.RELIEVED
        NoriAnimationMode.ROCK_BAND -> NoriExpression.ATTENTIVE
    },
    modifier: Modifier = Modifier,
) {
    val sprite = ImageBitmap.imageResource(R.drawable.nori_desktop_sprite)
    val transition = rememberInfiniteTransition(label = "nori-desktop-motion")
    val pulse by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(
                durationMillis = if (mode == NoriAnimationMode.ROCK_BAND) 430 else 1_800,
                easing = FastOutSlowInEasing,
            ),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "nori-pulse",
    )
    val noteFloat by transition.animateFloat(
        initialValue = 0f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(
            animation = tween(if (mode == NoriAnimationMode.ROCK_BAND) 700 else 1_500),
            repeatMode = RepeatMode.Restart,
        ),
        label = "nori-notes",
    )

    val animatedScale = when (mode) {
        NoriAnimationMode.BREATHING -> breathScale
        NoriAnimationMode.CALM_SINGING -> 0.98f + pulse * 0.025f
        NoriAnimationMode.ROCK_BAND -> 0.94f + pulse * 0.075f
    }
    val rotation = when (mode) {
        NoriAnimationMode.BREATHING -> 0f
        NoriAnimationMode.CALM_SINGING -> -2.2f + pulse * 4.4f
        NoriAnimationMode.ROCK_BAND -> -6f + pulse * 12f
    }
    val sourceOffset = when (expression) {
        NoriExpression.CALM -> IntOffset.Zero
        NoriExpression.ATTENTIVE -> IntOffset(sprite.width / 2, 0)
        NoriExpression.CONCERNED -> IntOffset(0, sprite.height / 2)
        NoriExpression.RELIEVED -> IntOffset(sprite.width / 2, sprite.height / 2)
    }
    val sourceSize = IntSize(sprite.width / 2, sprite.height / 2)

    Box(modifier = modifier, contentAlignment = Alignment.Center) {
        Canvas(Modifier.fillMaxSize()) {
            val side = size.minDimension
            val left = (size.width - side) / 2f
            val top = (size.height - side) / 2f
            translate(left, top) {
                scale(animatedScale, pivot = Offset(side / 2f, side * .86f)) {
                    rotate(rotation, pivot = Offset(side / 2f, side * .86f)) {
                        drawImage(
                            image = sprite,
                            srcOffset = sourceOffset,
                            srcSize = sourceSize,
                            dstOffset = IntOffset.Zero,
                            dstSize = IntSize(side.toInt(), side.toInt()),
                            filterQuality = FilterQuality.High,
                        )
                    }
                }
            }
        }

        if (mode != NoriAnimationMode.BREATHING) {
            val energetic = mode == NoriAnimationMode.ROCK_BAND
            Text(
                text = if (energetic) "♫" else "♪",
                color = if (energetic) Color(0xFFB56B43) else Color(0xFF35695C),
                fontSize = if (energetic) 34.sp else 27.sp,
                modifier = Modifier.align(Alignment.TopEnd)
                    .offset(x = (-14).dp, y = (20 - noteFloat * 14).dp)
                    .alpha(1f - noteFloat * .6f),
            )
        }
    }
}
