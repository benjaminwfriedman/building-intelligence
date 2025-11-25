import React, { useCallback } from 'react';
import { useDropzone } from 'react-dropzone';
import { CloudArrowUpIcon, PhotoIcon } from '@heroicons/react/24/outline';

interface ImageUploaderProps {
  onImageUpload: (imageData: { url: string; filename: string; base64: string }) => void;
  currentImage?: string;
}

export const ImageUploader: React.FC<ImageUploaderProps> = ({
  onImageUpload,
  currentImage,
}) => {
  const onDrop = useCallback(async (acceptedFiles: File[]) => {
    if (acceptedFiles.length === 0) return;

    const file = acceptedFiles[0];
    
    // Create object URL for display
    const imageUrl = URL.createObjectURL(file);
    
    // Convert to base64 for submission
    const reader = new FileReader();
    reader.onload = () => {
      const base64 = reader.result as string;
      onImageUpload({
        url: imageUrl,
        filename: file.name,
        base64: base64.split(',')[1], // Remove data:image/...;base64, prefix
      });
    };
    reader.readAsDataURL(file);
  }, [onImageUpload]);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'image/*': ['.png', '.jpg', '.jpeg'],
      'application/pdf': ['.pdf']
    },
    maxSize: 10 * 1024 * 1024, // 10MB
    multiple: false,
  });

  if (currentImage) {
    return (
      <div className="relative">
        <img
          src={currentImage}
          alt="Diagram"
          className="max-w-full h-auto border rounded-lg shadow-sm"
        />
        <button
          onClick={() => onImageUpload({ url: '', filename: '', base64: '' })}
          className="absolute top-2 right-2 bg-red-600 text-white px-3 py-1 rounded hover:bg-red-700 text-sm"
        >
          Remove
        </button>
      </div>
    );
  }

  return (
    <div
      {...getRootProps()}
      className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
        isDragActive
          ? 'border-blue-400 bg-blue-50'
          : 'border-gray-300 hover:border-gray-400'
      }`}
    >
      <input {...getInputProps()} />
      
      <div className="space-y-4">
        <div className="mx-auto w-16 h-16 text-gray-400">
          {isDragActive ? (
            <CloudArrowUpIcon className="w-full h-full" />
          ) : (
            <PhotoIcon className="w-full h-full" />
          )}
        </div>
        
        <div>
          {isDragActive ? (
            <p className="text-blue-600 font-medium">Drop the image here...</p>
          ) : (
            <>
              <p className="text-gray-700 font-medium">
                Drag & drop a diagram image here
              </p>
              <p className="text-gray-500 text-sm mt-1">
                or click to select a file
              </p>
              <p className="text-gray-400 text-xs mt-2">
                Supports PNG, JPG, JPEG, PDF (max 10MB)
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  );
};