import logging
import numpy as np
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from position_aware_cropper import PositionedCrop
from region_detector import RegionDetector
from position_aware_cropper import PositionAwareCropper

logger = logging.getLogger(__name__)

@dataclass
class IntegratedComponent:
    """Represents a component integrated from multiple analysis sources"""
    id: str
    type: str
    name: str
    properties: Dict[str, Any]
    position: Dict[str, float]
    dimensions: Dict[str, float]
    confidence: float
    source_analyses: List[str]
    global_position: Dict[str, float]

@dataclass
class IntegratedRelationship:
    """Represents a relationship integrated from multiple analysis sources"""
    source_id: str
    target_id: str
    type: str
    properties: Dict[str, Any]
    confidence: float
    reasoning: str
    source_analyses: List[str]

class MultiScaleIntegrator:
    """
    Integrates multi-scale analysis results into a comprehensive scene graph.
    Handles spatial correlation, deduplication, and relationship inference.
    """
    
    def __init__(self, 
                 position_tolerance: float = 0.05,
                 overlap_threshold: float = 0.3,
                 confidence_weight_global: float = 0.6,
                 confidence_weight_detailed: float = 0.8):
        self.position_tolerance = position_tolerance
        self.overlap_threshold = overlap_threshold
        self.confidence_weight_global = confidence_weight_global
        self.confidence_weight_detailed = confidence_weight_detailed
        
    def integrate_analyses(self, 
                         image: np.ndarray,
                         global_context: Dict[str, Any],
                         crop_analyses: List[Dict[str, Any]],
                         positioned_crops: List[PositionedCrop],
                         openai_integration: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main integration method that combines all analysis results.
        """
        logger.info("Starting multi-scale integration")
        
        # Step 1: Extract and normalize components from all sources
        components = self._extract_and_normalize_components(
            global_context, crop_analyses, positioned_crops, openai_integration
        )
        
        # Step 2: Deduplicate components using spatial correlation
        deduplicated_components = self._deduplicate_components(components)
        
        # Step 3: Extract relationships from all sources
        relationships = self._extract_and_validate_relationships(
            global_context, crop_analyses, openai_integration, deduplicated_components
        )
        
        # Step 4: Infer additional spatial relationships
        spatial_relationships = self._infer_spatial_relationships(
            deduplicated_components, positioned_crops
        )
        
        # Step 5: Merge and validate all relationships
        all_relationships = self._merge_relationships(relationships + spatial_relationships)
        
        # Step 6: Calculate quality metrics
        quality_metrics = self._calculate_quality_metrics(
            deduplicated_components, all_relationships, positioned_crops
        )
        
        # Step 7: Build final integrated result
        integrated_result = self._build_final_result(
            deduplicated_components, all_relationships, quality_metrics,
            global_context, image.shape[:2]
        )
        
        logger.info(f"Integration complete: {len(deduplicated_components)} components, {len(all_relationships)} relationships")
        return integrated_result
    
    def _extract_and_normalize_components(self, 
                                        global_context: Dict[str, Any],
                                        crop_analyses: List[Dict[str, Any]],
                                        positioned_crops: List[PositionedCrop],
                                        openai_integration: Dict[str, Any]) -> List[IntegratedComponent]:
        """Extract components from all sources and normalize to common format"""
        components = []
        
        # Extract from OpenAI integration (primary source)
        if 'components' in openai_integration:
            for comp in openai_integration['components']:
                components.append(IntegratedComponent(
                    id=comp.get('id', f"ai_comp_{len(components)}"),
                    type=comp.get('type', 'unknown'),
                    name=comp.get('name', 'Unknown'),
                    properties=comp.get('properties', {}),
                    position=comp.get('position', {'x': 0, 'y': 0}),
                    dimensions=comp.get('dimensions', {'width': 0, 'height': 0}),
                    confidence=comp.get('confidence', 0.7),
                    source_analyses=['openai_integration'],
                    global_position=self._normalize_position(comp.get('position', {'x': 0, 'y': 0}))
                ))
        
        # Extract from detailed crop analyses
        for i, (crop_analysis, positioned_crop) in enumerate(zip(crop_analyses, positioned_crops)):
            if 'detailed_components' not in crop_analysis:
                continue
                
            for comp in crop_analysis['detailed_components']:
                # Convert local position to global position
                local_pos = comp.get('local_position', {'x': 0, 'y': 0})
                global_pos = self._local_to_global_position(
                    local_pos, positioned_crop
                )
                
                components.append(IntegratedComponent(
                    id=comp.get('id', f"crop_{i}_comp_{len(components)}"),
                    type=comp.get('type', 'unknown'),
                    name=comp.get('name', 'Unknown'),
                    properties=comp.get('properties', {}),
                    position=global_pos,
                    dimensions=comp.get('dimensions', {'width': 10, 'height': 10}),
                    confidence=comp.get('confidence', 0.8),
                    source_analyses=[f'crop_{i}'],
                    global_position=self._normalize_position(global_pos)
                ))
        
        logger.info(f"Extracted {len(components)} components from all sources")
        return components
    
    def _deduplicate_components(self, components: List[IntegratedComponent]) -> List[IntegratedComponent]:
        """Remove duplicate components based on spatial proximity and similarity"""
        if len(components) <= 1:
            return components
        
        deduplicated = []
        used_indices = set()
        
        for i, comp1 in enumerate(components):
            if i in used_indices:
                continue
                
            # Find all similar components
            similar_components = [comp1]
            similar_indices = [i]
            
            for j, comp2 in enumerate(components[i+1:], i+1):
                if j in used_indices:
                    continue
                    
                if self._are_components_similar(comp1, comp2):
                    similar_components.append(comp2)
                    similar_indices.append(j)
            
            # Merge similar components
            merged_component = self._merge_similar_components(similar_components)
            deduplicated.append(merged_component)
            
            # Mark as used
            used_indices.update(similar_indices)
        
        logger.info(f"Deduplicated {len(components)} -> {len(deduplicated)} components")
        return deduplicated
    
    def _are_components_similar(self, comp1: IntegratedComponent, comp2: IntegratedComponent) -> bool:
        """Check if two components are likely the same component from different analyses"""
        # Check spatial proximity
        pos1 = comp1.global_position
        pos2 = comp2.global_position
        
        distance = np.sqrt(
            (pos1['x'] - pos2['x'])**2 + (pos1['y'] - pos2['y'])**2
        )
        
        if distance > self.position_tolerance:
            return False
        
        # Check type similarity
        if comp1.type != comp2.type and comp1.type != 'unknown' and comp2.type != 'unknown':
            return False
        
        # Check name similarity (simple string similarity)
        name_similarity = self._calculate_string_similarity(comp1.name, comp2.name)
        if name_similarity > 0.5:  # Names are somewhat similar
            return True
        
        # If very close spatially, consider similar even with different names
        return distance < self.position_tolerance / 2
    
    def _merge_similar_components(self, components: List[IntegratedComponent]) -> IntegratedComponent:
        """Merge multiple similar components into one"""
        if len(components) == 1:
            return components[0]
        
        # Use the component with highest confidence as base
        base_comp = max(components, key=lambda c: c.confidence)
        
        # Merge properties
        merged_properties = {}
        for comp in components:
            for key, value in comp.properties.items():
                if key not in merged_properties or value != '':
                    merged_properties[key] = value
        
        # Average positions weighted by confidence
        total_weight = sum(comp.confidence for comp in components)
        avg_x = sum(comp.global_position['x'] * comp.confidence for comp in components) / total_weight
        avg_y = sum(comp.global_position['y'] * comp.confidence for comp in components) / total_weight
        
        # Combine source analyses
        all_sources = []
        for comp in components:
            all_sources.extend(comp.source_analyses)
        
        return IntegratedComponent(
            id=base_comp.id,
            type=base_comp.type if base_comp.type != 'unknown' else components[0].type,
            name=base_comp.name if base_comp.name != 'Unknown' else components[0].name,
            properties=merged_properties,
            position={'x': avg_x, 'y': avg_y},
            dimensions=base_comp.dimensions,
            confidence=max(comp.confidence for comp in components),
            source_analyses=list(set(all_sources)),
            global_position={'x': avg_x, 'y': avg_y}
        )
    
    def _extract_and_validate_relationships(self,
                                          global_context: Dict[str, Any],
                                          crop_analyses: List[Dict[str, Any]],
                                          openai_integration: Dict[str, Any],
                                          components: List[IntegratedComponent]) -> List[IntegratedRelationship]:
        """Extract relationships from all sources and validate them"""
        relationships = []
        component_ids = {comp.id for comp in components}
        
        # Extract from OpenAI integration
        if 'relationships' in openai_integration:
            for rel in openai_integration['relationships']:
                source_id = rel.get('source_id')
                target_id = rel.get('target_id')
                
                # Validate that components exist
                if source_id in component_ids and target_id in component_ids:
                    relationships.append(IntegratedRelationship(
                        source_id=source_id,
                        target_id=target_id,
                        type=rel.get('type', 'UNKNOWN'),
                        properties=rel.get('properties', {}),
                        confidence=rel.get('confidence', 0.7),
                        reasoning=rel.get('reasoning', 'From OpenAI integration'),
                        source_analyses=['openai_integration']
                    ))
        
        # Extract from crop analyses
        for i, crop_analysis in enumerate(crop_analyses):
            if 'local_relationships' not in crop_analysis:
                continue
                
            for rel in crop_analysis['local_relationships']:
                source_id = rel.get('source_id')
                target_id = rel.get('target_id')
                
                if source_id in component_ids and target_id in component_ids:
                    relationships.append(IntegratedRelationship(
                        source_id=source_id,
                        target_id=target_id,
                        type=rel.get('type', 'UNKNOWN'),
                        properties=rel.get('properties', {}),
                        confidence=rel.get('confidence', 0.6),
                        reasoning=f'From detailed crop {i} analysis',
                        source_analyses=[f'crop_{i}']
                    ))
        
        logger.info(f"Extracted {len(relationships)} relationships from analyses")
        return relationships
    
    def _infer_spatial_relationships(self,
                                   components: List[IntegratedComponent],
                                   positioned_crops: List[PositionedCrop]) -> List[IntegratedRelationship]:
        """Infer additional relationships based on spatial proximity and layout"""
        spatial_relationships = []
        
        # Find adjacent components
        for i, comp1 in enumerate(components):
            for j, comp2 in enumerate(components[i+1:], i+1):
                relationship = self._analyze_spatial_relationship(comp1, comp2)
                if relationship:
                    spatial_relationships.append(relationship)
        
        # Find containment relationships based on crop boundaries
        for crop in positioned_crops:
            crop_components = self._find_components_in_crop(components, crop)
            if len(crop_components) > 1:
                # Components in the same crop are likely related
                for i, comp1 in enumerate(crop_components):
                    for comp2 in crop_components[i+1:]:
                        rel = IntegratedRelationship(
                            source_id=comp1.id,
                            target_id=comp2.id,
                            type='ADJACENT',
                            properties={'distance': self._calculate_distance(comp1, comp2)},
                            confidence=0.5,
                            reasoning='Components in same analysis crop',
                            source_analyses=['spatial_inference']
                        )
                        spatial_relationships.append(rel)
        
        logger.info(f"Inferred {len(spatial_relationships)} spatial relationships")
        return spatial_relationships
    
    def _analyze_spatial_relationship(self, 
                                    comp1: IntegratedComponent, 
                                    comp2: IntegratedComponent) -> Optional[IntegratedRelationship]:
        """Analyze the spatial relationship between two components"""
        distance = self._calculate_distance(comp1, comp2)
        
        # Too far apart to have a meaningful relationship
        if distance > 0.2:  # 20% of image width/height
            return None
        
        pos1 = comp1.global_position
        pos2 = comp2.global_position
        
        # Determine relationship type based on relative positions
        dx = pos2['x'] - pos1['x']
        dy = pos2['y'] - pos1['y']
        
        if abs(dx) < 0.02 and abs(dy) < 0.02:  # Very close
            rel_type = 'ADJACENT'
            confidence = 0.8
        elif abs(dy) < 0.02:  # Same horizontal level
            rel_type = 'PARALLEL_TO'
            confidence = 0.6
        elif abs(dx) < 0.02:  # Same vertical level
            if dy > 0:
                rel_type = 'BELOW'
            else:
                rel_type = 'ABOVE'
            confidence = 0.6
        elif distance < 0.1:  # Close but not aligned
            rel_type = 'ADJACENT'
            confidence = 0.5
        else:
            return None
        
        return IntegratedRelationship(
            source_id=comp1.id,
            target_id=comp2.id,
            type=rel_type,
            properties={'distance': distance, 'dx': dx, 'dy': dy},
            confidence=confidence,
            reasoning=f'Spatial analysis: distance={distance:.3f}',
            source_analyses=['spatial_inference']
        )
    
    def _merge_relationships(self, relationships: List[IntegratedRelationship]) -> List[IntegratedRelationship]:
        """Merge duplicate relationships and resolve conflicts"""
        # Group relationships by source-target pairs
        relationship_groups = {}
        
        for rel in relationships:
            key = (rel.source_id, rel.target_id)
            if key not in relationship_groups:
                relationship_groups[key] = []
            relationship_groups[key].append(rel)
        
        merged_relationships = []
        
        for (source_id, target_id), group in relationship_groups.items():
            if len(group) == 1:
                merged_relationships.append(group[0])
            else:
                # Merge multiple relationships between same components
                merged = self._merge_relationship_group(group)
                merged_relationships.append(merged)
        
        logger.info(f"Merged {len(relationships)} -> {len(merged_relationships)} relationships")
        return merged_relationships
    
    def _merge_relationship_group(self, relationships: List[IntegratedRelationship]) -> IntegratedRelationship:
        """Merge multiple relationships between the same components"""
        # Use the relationship with highest confidence as base
        base_rel = max(relationships, key=lambda r: r.confidence)
        
        # Combine source analyses
        all_sources = []
        for rel in relationships:
            all_sources.extend(rel.source_analyses)
        
        # Merge properties
        merged_properties = {}
        for rel in relationships:
            merged_properties.update(rel.properties)
        
        return IntegratedRelationship(
            source_id=base_rel.source_id,
            target_id=base_rel.target_id,
            type=base_rel.type,
            properties=merged_properties,
            confidence=max(rel.confidence for rel in relationships),
            reasoning=f"Merged from {len(relationships)} sources: {base_rel.reasoning}",
            source_analyses=list(set(all_sources))
        )
    
    def _calculate_quality_metrics(self,
                                 components: List[IntegratedComponent],
                                 relationships: List[IntegratedRelationship],
                                 positioned_crops: List[PositionedCrop]) -> Dict[str, Any]:
        """Calculate quality metrics for the integrated result"""
        if not components:
            return {'overall_confidence': 0.0, 'coverage': 0.0}
        
        # Component confidence statistics
        component_confidences = [comp.confidence for comp in components]
        avg_component_confidence = sum(component_confidences) / len(component_confidences)
        
        # Relationship confidence statistics
        if relationships:
            relationship_confidences = [rel.confidence for rel in relationships]
            avg_relationship_confidence = sum(relationship_confidences) / len(relationship_confidences)
        else:
            avg_relationship_confidence = 0.5
        
        # Coverage: how much of the image was analyzed in detail
        total_crop_area = sum(crop.crop_width * crop.crop_height for crop in positioned_crops)
        if positioned_crops:
            total_image_area = positioned_crops[0].global_width * positioned_crops[0].global_height
            coverage = min(1.0, total_crop_area / total_image_area)
        else:
            coverage = 0.0
        
        # Source diversity: how many different analysis sources contributed
        all_sources = set()
        for comp in components:
            all_sources.update(comp.source_analyses)
        source_diversity = len(all_sources)
        
        overall_confidence = (
            avg_component_confidence * 0.4 +
            avg_relationship_confidence * 0.3 +
            coverage * 0.2 +
            min(1.0, source_diversity / 5) * 0.1
        )
        
        return {
            'overall_confidence': overall_confidence,
            'avg_component_confidence': avg_component_confidence,
            'avg_relationship_confidence': avg_relationship_confidence,
            'coverage': coverage,
            'source_diversity': source_diversity,
            'total_components': len(components),
            'total_relationships': len(relationships)
        }
    
    def _build_final_result(self,
                          components: List[IntegratedComponent],
                          relationships: List[IntegratedRelationship],
                          quality_metrics: Dict[str, Any],
                          global_context: Dict[str, Any],
                          image_shape: Tuple[int, int]) -> Dict[str, Any]:
        """Build the final integrated scene graph result"""
        
        # Convert integrated components back to standard format
        standard_components = []
        for comp in components:
            standard_components.append({
                'id': comp.id,
                'type': comp.type,
                'name': comp.name,
                'properties': comp.properties,
                'position': comp.position,
                'dimensions': comp.dimensions,
                'confidence': comp.confidence,
                'source_analyses': comp.source_analyses
            })
        
        # Convert integrated relationships back to standard format
        standard_relationships = []
        for rel in relationships:
            standard_relationships.append({
                'source_id': rel.source_id,
                'target_id': rel.target_id,
                'type': rel.type,
                'properties': rel.properties,
                'confidence': rel.confidence,
                'reasoning': rel.reasoning,
                'source_analyses': rel.source_analyses
            })
        
        # Extract metadata from global context
        metadata = {
            'analysis_method': 'multi_scale_integration',
            'image_dimensions': {'width': image_shape[1], 'height': image_shape[0]},
            'quality_metrics': quality_metrics
        }
        
        if 'diagram_overview' in global_context:
            overview = global_context['diagram_overview']
            metadata.update({
                'diagram_type': overview.get('type', 'unknown'),
                'scale': overview.get('scale', ''),
                'orientation': overview.get('orientation', '')
            })
        
        return {
            'title': global_context.get('diagram_overview', {}).get('title', 'Engineering Diagram'),
            'components': standard_components,
            'relationships': standard_relationships,
            'metadata': metadata
        }
    
    # Helper methods
    
    def _normalize_position(self, position: Dict[str, float]) -> Dict[str, float]:
        """Normalize position to 0-1 range"""
        # This would need image dimensions, for now return as-is
        return position
    
    def _local_to_global_position(self, local_pos: Dict[str, float], crop: PositionedCrop) -> Dict[str, float]:
        """Convert local crop position to global image position"""
        return {
            'x': crop.crop_x + local_pos.get('x', 0),
            'y': crop.crop_y + local_pos.get('y', 0)
        }
    
    def _calculate_string_similarity(self, str1: str, str2: str) -> float:
        """Simple string similarity calculation"""
        if not str1 or not str2:
            return 0.0
        
        str1, str2 = str1.lower(), str2.lower()
        if str1 == str2:
            return 1.0
        
        # Simple overlap-based similarity
        words1 = set(str1.split())
        words2 = set(str2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_distance(self, comp1: IntegratedComponent, comp2: IntegratedComponent) -> float:
        """Calculate normalized distance between two components"""
        pos1 = comp1.global_position
        pos2 = comp2.global_position
        
        return np.sqrt((pos1['x'] - pos2['x'])**2 + (pos1['y'] - pos2['y'])**2)
    
    def _find_components_in_crop(self, components: List[IntegratedComponent], crop: PositionedCrop) -> List[IntegratedComponent]:
        """Find all components that are within a specific crop region"""
        crop_components = []
        
        for comp in components:
            pos = comp.global_position
            
            # Check if component is within crop bounds
            if (crop.crop_x <= pos['x'] <= crop.crop_x + crop.crop_width and
                crop.crop_y <= pos['y'] <= crop.crop_y + crop.crop_height):
                crop_components.append(comp)
        
        return crop_components