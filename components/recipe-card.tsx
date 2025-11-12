import React from 'react';
import { StyleSheet, View, ScrollView, Linking } from 'react-native';
import { ThemedText } from '@/components/themed-text';
import { ThemedView } from '@/components/themed-view';
import { useColorScheme } from '@/hooks/use-color-scheme';
import { Colors } from '@/constants/theme';
import { Recipe } from '@/types/video';
import { IconSymbol } from '@/components/ui/icon-symbol';

interface RecipeCardProps {
  recipe: Recipe;
}

export function RecipeCard({ recipe }: RecipeCardProps) {
  const colorScheme = useColorScheme();

  // Safety check - ensure recipe exists and has required fields
  if (!recipe || typeof recipe !== 'object') {
    return null;
  }

  // Ensure arrays exist
  const ingredients = Array.isArray(recipe.ingredients) ? recipe.ingredients : [];
  const instructions = Array.isArray(recipe.instructions) ? recipe.instructions : [];
  const tips = Array.isArray(recipe.tips) ? recipe.tips : [];

  // Get safe color scheme
  const safeColorScheme = colorScheme ?? 'dark';
  const colors = Colors[safeColorScheme] || Colors.dark;

  const getDifficultyColor = (difficulty?: string) => {
    switch (difficulty?.toLowerCase()) {
      case 'easy':
        return '#4CAF50';
      case 'medium':
        return '#FF9800';
      case 'hard':
        return '#F44336';
      default:
        return colors.icon;
    }
  };

  return (
    <ThemedView style={styles.container}>
      <ScrollView showsVerticalScrollIndicator={false}>
        {/* Recipe Header */}
        <View style={styles.header}>
          <ThemedText type="title" style={styles.recipeName}>
            {recipe.recipeName || 'Untitled Recipe'}
          </ThemedText>
          {recipe.difficulty && (
            <View style={[styles.difficultyBadge, { backgroundColor: getDifficultyColor(recipe.difficulty) + '20' }]}>
              <ThemedText style={[styles.difficultyText, { color: getDifficultyColor(recipe.difficulty) }]}>
                {recipe.difficulty.toUpperCase()}
              </ThemedText>
            </View>
          )}
        </View>

        {/* Description */}
        {recipe.description && (
          <ThemedText style={styles.description}>
            {recipe.description}
          </ThemedText>
        )}

        {/* Recipe Metadata */}
        <View style={styles.metadataContainer}>
          {recipe.servings && (
            <View style={styles.metadataItem}>
              <IconSymbol name="person.2.fill" size={16} color={colors.tint} />
              <ThemedText style={styles.metadataText}>{recipe.servings} servings</ThemedText>
            </View>
          )}
          {recipe.prepTime && (
            <View style={styles.metadataItem}>
              <IconSymbol name="clock.fill" size={16} color={Colors[colorScheme ?? 'dark'].tint} />
              <ThemedText style={styles.metadataText}>Prep: {recipe.prepTime}</ThemedText>
            </View>
          )}
          {recipe.cookTime && (
            <View style={styles.metadataItem}>
              <IconSymbol name="flame.fill" size={16} color={Colors[colorScheme ?? 'dark'].tint} />
              <ThemedText style={styles.metadataText}>Cook: {recipe.cookTime}</ThemedText>
            </View>
          )}
          {recipe.totalTime && (
            <View style={styles.metadataItem}>
              <IconSymbol name="timer" size={16} color={Colors[colorScheme ?? 'dark'].tint} />
              <ThemedText style={styles.metadataText}>Total: {recipe.totalTime}</ThemedText>
            </View>
          )}
          {recipe.cuisine && (
            <View style={styles.metadataItem}>
              <IconSymbol name="globe" size={16} color={Colors[colorScheme ?? 'dark'].tint} />
              <ThemedText style={styles.metadataText}>{recipe.cuisine}</ThemedText>
            </View>
          )}
        </View>

        {/* Ingredients Section */}
        <View style={styles.section}>
          <View style={styles.sectionTitle}>
            <IconSymbol name="list.bullet" size={18} color={colors.tint} />
            <ThemedText type="subtitle" style={styles.sectionTitleText}>
              Ingredients
            </ThemedText>
          </View>
          <View style={styles.ingredientsList}>
            {ingredients.map((ingredient, index) => (
              ingredient && typeof ingredient === 'object' ? (
              <View key={index} style={styles.ingredientItem}>
                <View style={styles.ingredientBullet} />
                <View style={styles.ingredientContent}>
                  <ThemedText style={styles.ingredientName}>
                    {ingredient.name || 'Unknown ingredient'}
                  </ThemedText>
                  {(ingredient.amount || ingredient.unit) && (
                    <ThemedText style={styles.ingredientAmount}>
                      {[ingredient.amount, ingredient.unit].filter(Boolean).join(' ')}
                    </ThemedText>
                  )}
                  {ingredient.notes && (
                    <ThemedText style={styles.ingredientNotes}>
                      ({ingredient.notes})
                    </ThemedText>
                  )}
                </View>
              </View>
              ) : null
            ))}
          </View>
        </View>

        {/* Instructions Section */}
        <View style={styles.section}>
          <View style={styles.sectionTitle}>
            <IconSymbol name="list.number" size={18} color={colors.tint} />
            <ThemedText type="subtitle" style={styles.sectionTitleText}>
              Instructions
            </ThemedText>
          </View>
          <View style={styles.instructionsList}>
            {instructions.map((step, index) => (
              step && typeof step === 'object' ? (
              <View key={index} style={styles.instructionItem}>
                <View style={[styles.stepNumber, { backgroundColor: colors.tint }]}>
                  <ThemedText style={styles.stepNumberText}>
                    {step.stepNumber || index + 1}
                  </ThemedText>
                </View>
                <View style={styles.instructionContent}>
                  <ThemedText style={styles.instructionText}>
                    {step.instruction || 'No instruction provided'}
                  </ThemedText>
                  {(step.duration || step.temperature) && (
                    <View style={styles.instructionMeta}>
                      {step.duration && (
                        <View style={styles.instructionMetaItem}>
                          <IconSymbol name="clock.fill" size={12} color={colors.icon} />
                          <ThemedText style={styles.instructionMetaText}>{step.duration}</ThemedText>
                        </View>
                      )}
                      {step.temperature && (
                        <View style={styles.instructionMetaItem}>
                          <IconSymbol name="thermometer" size={12} color={colors.icon} />
                          <ThemedText style={styles.instructionMetaText}>{step.temperature}</ThemedText>
                        </View>
                      )}
                    </View>
                  )}
                </View>
              </View>
              ) : null
            ))}
          </View>
        </View>

        {/* Tips Section */}
        {tips.length > 0 && (
          <View style={styles.section}>
            <View style={styles.sectionTitle}>
              <IconSymbol name="lightbulb.fill" size={18} color={colors.tint} />
              <ThemedText type="subtitle" style={styles.sectionTitleText}>
                Tips
              </ThemedText>
            </View>
            <View style={styles.tipsList}>
              {tips.map((tip, index) => (
                <View key={index} style={styles.tipItem}>
                  <IconSymbol name="star.fill" size={14} color={colors.tint} />
                  <ThemedText style={styles.tipText}>{tip}</ThemedText>
                </View>
              ))}
            </View>
          </View>
        )}
      </ScrollView>
    </ThemedView>
  );
}

const styles = StyleSheet.create({
  container: {
    borderRadius: 16,
    padding: 20,
    marginVertical: 12,
    borderWidth: 1,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    marginBottom: 12,
  },
  recipeName: {
    flex: 1,
    fontSize: 24,
    fontWeight: 'bold',
    marginRight: 12,
  },
  difficultyBadge: {
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 12,
  },
  difficultyText: {
    fontSize: 12,
    fontWeight: '600',
  },
  description: {
    fontSize: 16,
    lineHeight: 24,
    marginBottom: 16,
    opacity: 0.8,
  },
  metadataContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 12,
    marginBottom: 24,
    paddingBottom: 16,
    borderBottomWidth: 1,
    opacity: 0.3,
  },
  metadataItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  metadataText: {
    fontSize: 14,
  },
  section: {
    marginBottom: 24,
  },
  sectionTitle: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 16,
  },
  sectionTitleText: {
    fontSize: 20,
    fontWeight: '600',
  },
  ingredientsList: {
    gap: 12,
  },
  ingredientItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
  },
  ingredientBullet: {
    width: 6,
    height: 6,
    borderRadius: 3,
    backgroundColor: '#FF6B6B',
    marginTop: 8,
  },
  ingredientContent: {
    flex: 1,
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'baseline',
    gap: 8,
  },
  ingredientName: {
    fontSize: 16,
    fontWeight: '500',
  },
  ingredientAmount: {
    fontSize: 16,
    opacity: 0.7,
    fontWeight: '600',
  },
  ingredientNotes: {
    fontSize: 14,
    opacity: 0.6,
    fontStyle: 'italic',
  },
  instructionsList: {
    gap: 16,
  },
  instructionItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
  },
  stepNumber: {
    width: 32,
    height: 32,
    borderRadius: 16,
    justifyContent: 'center',
    alignItems: 'center',
    flexShrink: 0,
  },
  stepNumberText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: 'bold',
  },
  instructionContent: {
    flex: 1,
  },
  instructionText: {
    fontSize: 16,
    lineHeight: 24,
    marginBottom: 4,
  },
  instructionMeta: {
    flexDirection: 'row',
    gap: 12,
    marginTop: 4,
  },
  instructionMetaItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  instructionMetaText: {
    fontSize: 12,
    opacity: 0.7,
  },
  tipsList: {
    gap: 10,
  },
  tipItem: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
  },
  tipText: {
    flex: 1,
    fontSize: 14,
    lineHeight: 20,
    opacity: 0.8,
  },
});

